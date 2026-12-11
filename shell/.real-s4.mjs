import { chromium } from "playwright";

const WEB = "http://127.0.0.1:19461/";
const TOKEN = "uat-web-token-0123456789abcdef0123456789";
const SESSION_ID = "e311899f53f94797b6a2cd4f5ed3dd57";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const consoleErrors = [];
page.on("console", (m) => {
  if (m.type() === "error") consoleErrors.push(m.text());
});
page.on("pageerror", (e) => consoleErrors.push(`pageerror: ${e.message}`));
await page.addInitScript(([token]) => {
  localStorage.setItem("minihns.web.token", token);
}, [TOKEN]);
await page.goto(WEB);
await page.waitForSelector(`[data-testid="session-item-${SESSION_ID}"]`, { timeout: 20000 });
await page.getByTestId(`session-item-${SESSION_ID}`).click();
await page.waitForSelector('[data-testid="readonly-badge"]', { timeout: 30000 });

const readonly = {
  badge: await page.getByTestId("readonly-badge").innerText(),
  inputDisabled: await page.getByTestId("composer-input").isDisabled(),
  sendCount: await page.getByTestId("composer-send").count(),
  resumeLabel: await page.getByTestId("composer-resume").innerText(),
};

// 只读期间发送按钮不存在，先点续聊。
await page.getByTestId("composer-resume").click();
await page.getByTestId("composer-input").waitFor({ state: "visible" });
await page.waitForFunction(
  () => {
    const el = document.querySelector('[data-testid="composer-input"]');
    return el !== null && !el.disabled;
  },
  { timeout: 60000 },
);
const afterResume = {
  badgeCount: await page.getByTestId("readonly-badge").count(),
  inputEnabled: !(await page.getByTestId("composer-input").isDisabled()),
  resumeError: (await page.getByTestId("resume-error").count()) === 0
    ? null
    : await page.getByTestId("resume-error").innerText(),
};

await page.getByTestId("composer-input").fill("只回复两个字：继续");
await page.getByTestId("composer-send").click();
await page.waitForFunction(
  () => {
    const rows = [...document.querySelectorAll('[data-testid="message-row"]')];
    const last = rows[rows.length - 1];
    return last !== undefined && !last.textContent.includes("等待");
  },
  { timeout: 5000 },
).catch(() => undefined);
// 等助手回答（真实模型）落定
await page.waitForFunction(
  () => {
    const rows = [...document.querySelectorAll('[data-testid="message-row"]')];
    const last = rows[rows.length - 1];
    return last !== undefined && /继续/.test(last.textContent) && last.textContent.length <= 40;
  },
  { timeout: 180000 },
);
const turn = await page.evaluate(() => {
  const rows = [...document.querySelectorAll('[data-testid="message-row"]')];
  return rows.slice(-2).map((row) => row.innerText.replace(/\s+/g, " ").trim().slice(0, 80));
});

// 响应式：375 / 900 / 1440
const widths = {};
for (const [label, width] of [["375", 375], ["900", 900], ["1440", 1440]]) {
  await page.setViewportSize({ width, height: 900 });
  await page.waitForTimeout(400);
  widths[label] = {
    canvas: Math.round((await page.getByTestId("canvas-scroll").boundingBox()).width),
    sidebarVisible: await page.getByTestId("session-sidebar").isVisible(),
    sidebarToggleVisible: await page.getByTestId("sidebar-toggle").isVisible(),
    hOverflow: await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth),
  };
}

// 对比度：两主题采样次级/更次级文本
await page.setViewportSize({ width: 1440, height: 900 });
const contrast = await page.evaluate(() => {
  const lum = (color) => {
    const m = color.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const [r, g, b] = m[1].split(",").map((s) => parseFloat(s) / 255);
    const f = (c) => (c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const bg = () => {
    let node = document.querySelector('[data-testid="session-canvas"]');
    while (node) {
      const color = getComputedStyle(node).backgroundColor;
      const m = color.match(/rgba?\(([^)]+)\)/);
      if (m && (m[1].split(",")[3] === undefined || parseFloat(m[1].split(",")[3]) > 0.5)) return color;
      node = node.parentElement;
    }
    return "rgb(10,10,10)";
  };
  return [...document.querySelectorAll(".text-neutral-500, .text-neutral-600")]
    .slice(0, 10)
    .map((el) => {
      const a = lum(getComputedStyle(el).color);
      const b = lum(bg());
      return {
        text: (el.textContent || "").trim().slice(0, 20),
        ratio: Math.round((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) * 100) / 100,
      };
    });
});

console.log(JSON.stringify({ readonly, afterResume, turn, widths, contrast, consoleErrors }, null, 2));
await browser.close();
