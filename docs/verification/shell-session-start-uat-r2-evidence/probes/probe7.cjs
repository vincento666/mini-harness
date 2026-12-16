// 独立验收探针 7：settings 带 default_provider_id 时的单入口新建会话
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";
const facts = {};

(async () => {
  const browser = await chromium.launch({
    executablePath: "/opt/google/chrome/chrome",
    args: ["--no-sandbox"],
  });
  const list = await fetch(BASE + "/api/providers", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
  }).then((response) => response.json());
  facts.hostDefault = list.default_provider_id;
  const settings = {
    profiles: [],
    default_provider_id: list.default_provider_id,
    defaults: { preset: "standard" },
    display: { theme: "system", showCodes: false },
    notifications: { enabled: true },
  };
  const ctx = await browser.newContext({ viewport: { width: 1214, height: 900 } });
  await ctx.addInitScript(
    ([token, key, value]) => {
      localStorage.setItem(token, value.token);
      localStorage.setItem(key, value.settings);
    },
    ["minihns.web.token", "shell:settings:1", { token: WEB_TOKEN, settings: JSON.stringify(settings) }],
  );
  const page = await ctx.newPage();
  const creates = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/sessions") {
      creates.push(request.postDataJSON());
    }
  });
  await page.goto(BASE + "/");
  await page.getByTestId("app-ready").waitFor({ timeout: 20000 });
  facts.guide = await page.getByTestId("start-dialog").count();
  await page.getByTestId("new-session-open").click();
  await page.waitForTimeout(3000);
  facts.createSession = {
    requests: creates,
    createError: await page.evaluate(
      () => document.querySelector('[data-testid="create-error"]')?.textContent ?? null,
    ),
    canvas: await page.evaluate(() => document.querySelector('[data-testid="session-canvas"]') !== null),
    sessionItems: await page.locator('[data-testid^="session-item-"]').count(),
    bodyHasToken: creates.some((body) => JSON.stringify(body).includes("sk-")),
  };
  await page.screenshot({ path: path.join(OUT, "R2-24-created-session-1214.png") });
  await page.setViewportSize({ width: 720, height: 900 });
  await page.waitForTimeout(400);
  facts.narrow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  await page.screenshot({ path: path.join(OUT, "R2-25-session-720.png") });
  fs.writeFileSync(path.join(OUT, "probe7-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await ctx.close();
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
