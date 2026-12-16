// 独立验收探针 1：首屏 / 遮罩 / 骨架 / 无 provider 新建会话
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";

fs.mkdirSync(OUT, { recursive: true });

(async () => {
  const browser = await chromium.launch({
    executablePath: "/opt/google/chrome/chrome",
    args: ["--no-sandbox"],
  });
  const facts = {};

  // A. 无令牌首开（1214）：引导是首屏，遮罩实测
  {
    const ctx = await browser.newContext({ viewport: { width: 1214, height: 900 } });
    const page = await ctx.newPage();
    await page.goto(BASE + "/");
    await page.getByTestId("start-dialog").waitFor({ timeout: 20000 });
    await page.waitForTimeout(300);
    facts.firstOpenNoToken = await page.evaluate(() => {
      const dialog = document.querySelector('[data-testid="start-dialog"]');
      const overlay = dialog.parentElement;
      const cs = getComputedStyle(overlay);
      const backdrop = document.querySelector('[data-testid="start-backdrop"]');
      const aside = backdrop ? backdrop.querySelector("aside") : null;
      return {
        startDialog: document.querySelectorAll('[data-testid="start-dialog"]').length,
        tokenModal: document.querySelectorAll('[data-testid="token-modal"]').length,
        overlayClass: overlay.className,
        overlayBackground: cs.backgroundColor,
        backdropFilter: cs.backdropFilter,
        webkitBackdropFilter: cs.webkitBackdropFilter || null,
        backdropPresent: backdrop !== null,
        backdropSidebarWidth: aside ? getComputedStyle(aside).width : null,
        hasSessionIdText: /会话\s*ID|session[_-]?id/i.test(document.body.innerText),
        bodyPreview: document.body.innerText.replace(/\s+/g, " ").slice(0, 220),
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-01-firstopen-1214.png") });
    // 引导里不含会话 id 输入
    facts.firstOpenNoToken.hostTokenField = await page.getByTestId("provider-host-token").count();
    facts.skeleton = await page.evaluate(() => {
      const backdrop = document.querySelector('[data-testid="start-backdrop"]');
      if (backdrop === null) return null;
      const aside = backdrop.querySelector("aside");
      const header = aside.querySelector("div");
      const main = backdrop.querySelector("main");
      const mainHeader = main.querySelector("div");
      const rect = (el) => {
        const r = el.getBoundingClientRect();
        return { x: r.x, y: r.y, w: r.width, h: r.height };
      };
      return {
        sidebar: rect(aside),
        sidebarHeader: rect(header),
        mainHeader: rect(mainHeader),
        skeletonText: backdrop.innerText.replace(/\s+/g, " ").slice(0, 120),
      };
    });
    await ctx.close();
  }

  // B. 720 首开
  {
    const ctx = await browser.newContext({ viewport: { width: 720, height: 900 } });
    const page = await ctx.newPage();
    await page.goto(BASE + "/");
    await page.getByTestId("start-dialog").waitFor({ timeout: 20000 });
    await page.waitForTimeout(300);
    facts.firstOpen720 = await page.evaluate(() => {
      const dialog = document.querySelector('[data-testid="start-dialog"]');
      const rect = dialog.getBoundingClientRect();
      const overlay = dialog.parentElement;
      return {
        dialog: { x: rect.x, y: rect.y, w: rect.width, h: rect.height },
        viewport: { w: innerWidth, h: innerHeight },
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        overlayBackground: getComputedStyle(overlay).backgroundColor,
        backdropFilter: getComputedStyle(overlay).backdropFilter,
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-02-firstopen-720.png") });
    await ctx.close();
  }

  // C. 有令牌、无 provider：引导 → 稍后 → 应用；骨架 vs 真实布局；点 + 的错误
  {
    const ctx = await browser.newContext({ viewport: { width: 1214, height: 900 } });
    await ctx.addInitScript(
      ([key, value]) => localStorage.setItem(key, value),
      ["minihns.web.token", WEB_TOKEN],
    );
    const page = await ctx.newPage();
    const creates = [];
    page.on("response", async (response) => {
      if (response.request().method() === "POST" && new URL(response.url()).pathname === "/api/sessions") {
        let body = null;
        try {
          body = await response.text();
        } catch {
          body = "<unreadable>";
        }
        creates.push({ status: response.status(), body });
      }
    });
    await page.goto(BASE + "/");
    await page.getByTestId("start-dialog").waitFor({ timeout: 20000 });
    await page.getByTestId("start-skip").click();
    await page.getByTestId("app-ready").waitFor({ timeout: 20000 });
    await page.waitForTimeout(500);
    facts.appLayout = await page.evaluate(() => {
      const sidebar = document.querySelector('[data-testid="session-sidebar"]');
      const header = document.querySelector('[data-testid="sidebar-header"]');
      const rect = (el) => {
        const r = el.getBoundingClientRect();
        return { x: r.x, y: r.y, w: r.width, h: r.height };
      };
      return {
        sidebar: sidebar ? rect(sidebar) : null,
        sidebarHeader: header ? rect(header) : null,
        sidebarText: sidebar ? sidebar.innerText.replace(/\s+/g, " ").slice(0, 120) : null,
        startDialogCount: document.querySelectorAll('[data-testid="start-dialog"]').length,
        tokenModalCount: document.querySelectorAll('[data-testid="token-modal"]').length,
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-04-app-after-skip.png") });
    // 无 provider 时点 +：请求体与界面错误
    await page.getByTestId("new-session-open").click();
    await page.waitForTimeout(3000);
    facts.noProviderCreate = await page.evaluate(() => ({
      createError: document.querySelector('[data-testid="create-error"]')?.textContent ?? null,
      sessionsError: document.querySelector('[data-testid="sessions-error"]')?.textContent ?? null,
      appReady: document.querySelectorAll('[data-testid="app-ready"]').length,
      canvas: document.querySelector('[data-testid="canvas-empty"]')?.textContent ?? null,
      newSessionDialog: document.querySelectorAll('[data-testid="new-session-dialog"]').length,
    }));
    facts.noProviderCreate.responses = creates;
    await page.screenshot({ path: path.join(OUT, "R2-05-no-provider-create-error.png") });
    await ctx.close();
  }

  fs.writeFileSync(path.join(OUT, "probe1-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
