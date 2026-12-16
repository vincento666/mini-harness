// 独立验收探针 6：单入口 / 弹窗无会话 id / 新建会话请求体 / 720 布局
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";
const CONFIG = "/tmp/uat-r2/config/providers.json";
const facts = {};

(async () => {
  const browser = await chromium.launch({
    executablePath: "/opt/google/chrome/chrome",
    args: ["--no-sandbox"],
  });
  const ctx = await browser.newContext({ viewport: { width: 1214, height: 900 } });
  await ctx.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    ["minihns.web.token", WEB_TOKEN],
  );
  const page = await ctx.newPage();
  const creates = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/sessions") {
      creates.push(request.postDataJSON());
    }
  });

  // 1) 暂时移走 provider 文件，让引导再出现，检查弹窗里没有任何会话 id 输入
  const backup = fs.readFileSync(CONFIG);
  try {
    fs.unlinkSync(CONFIG);
    await page.goto(BASE + "/");
    await page.getByTestId("start-dialog").waitFor({ timeout: 20000 });
    facts.guideFields = await page.evaluate(() => {
      const dialog = document.querySelector('[data-testid="start-dialog"]');
      const fields = Array.from(dialog.querySelectorAll("input, select, textarea")).map((el) => ({
        testid: el.getAttribute("data-testid"),
        name: el.getAttribute("name"),
        id: el.getAttribute("id"),
        type: el.getAttribute("type"),
        placeholder: el.getAttribute("placeholder"),
      }));
      return {
        fields,
        sessionIdLike: fields.filter((field) =>
          /session[_-]?id/i.test(`${field.name ?? ""} ${field.id ?? ""} ${field.testid ?? ""}`),
        ),
        uuidLikeValues: fields.map((field) => field.placeholder ?? "").filter((value) =>
          /[0-9a-f]{32}/i.test(value),
        ),
        text: dialog.innerText.replace(/\s+/g, " "),
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-20-guide-no-session-id.png") });
  } finally {
    fs.writeFileSync(CONFIG, backup);
  }

  // 2) 单入口：左栏标题行只有一个新建入口，工作区组头没有「＋」
  await page.goto(BASE + "/");
  await page.getByTestId("app-ready").waitFor({ timeout: 20000 });
  await page.getByTestId("start-dialog").waitFor({ state: "detached", timeout: 5000 }).catch(() => {});
  facts.entries = await page.evaluate(() => {
    const header = document.querySelector('[data-testid="sidebar-header"]');
    const groups = Array.from(document.querySelectorAll('[data-testid="session-group"]'));
    return {
      newSessionOpen: document.querySelectorAll('[data-testid="new-session-open"]').length,
      headerButtons: Array.from(header.querySelectorAll("button")).map((el) => el.getAttribute("data-testid")),
      headerIconCount: header.querySelectorAll("svg").length,
      groupAddButtons: groups.reduce((sum, group) => sum + group.querySelectorAll("button").length, 0),
      groupAddCandidates: groups.map((group) =>
        Array.from(group.querySelectorAll("button")).map((el) => el.getAttribute("data-testid") ?? el.getAttribute("aria-label") ?? el.textContent),
      ),
      newSessionDialogs: document.querySelectorAll('[data-testid="new-session-dialog"]').length,
    };
  });
  await page.screenshot({ path: path.join(OUT, "R2-21-app-1214.png") });

  // 3) 点 + 真建会话：请求体只带 provider_id
  await page.getByTestId("new-session-open").click();
  await page.waitForTimeout(3000);
  facts.createSession = {
    requests: creates,
    createError: await page.evaluate(
      () => document.querySelector('[data-testid="create-error"]')?.textContent ?? null,
    ),
    canvas: await page.evaluate(
      () => document.querySelector('[data-testid="session-canvas"]') !== null,
    ),
    sessionItems: await page.locator('[data-testid^="session-item-"]').count(),
  };
  await page.screenshot({ path: path.join(OUT, "R2-22-created-session.png") });

  // 4) 720 应用布局
  await page.setViewportSize({ width: 720, height: 900 });
  await page.waitForTimeout(500);
  facts.narrow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    sidebarVisible: document.querySelector('[data-testid="session-sidebar"]') !== null,
    sidebarToggle: document.querySelectorAll('[data-testid="sidebar-toggle"]').length,
    canvasVisible: document.querySelector('[data-testid="canvas-scroll"]') !== null,
    intro: document.querySelector('[data-testid="session-sidebar"]')?.innerText.replace(/\s+/g, " ").slice(0, 80),
  }));
  await page.screenshot({ path: path.join(OUT, "R2-23-app-720.png") });

  // 5) 预设内切换时 token 是否被带过去（编辑态）
  await page.setViewportSize({ width: 1214, height: 900 });
  await page.getByTestId("settings-open").click();
  await page.getByTestId("settings-providers").waitFor();
  await page.getByTestId("provider-edit").first().click();
  await page.getByTestId("provider-token").fill("sk-draft-typed");
  await page.getByTestId("provider-preset").selectOption("openrouter");
  facts.tokenAcrossPreset = await page.evaluate(() => ({
    token: document.querySelector('[data-testid="provider-token"]')?.value,
    endpoint: document.querySelector('[data-testid="provider-endpoint"]')?.textContent,
  }));

  fs.writeFileSync(path.join(OUT, "probe6-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await ctx.close();
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
