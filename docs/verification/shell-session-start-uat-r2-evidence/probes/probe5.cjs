// 独立验收探针 5：设置里留空 token 保存是否沿用旧 token 且不改默认模型（不切模式）
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";
const facts = { posts: [] };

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
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (request.method() === "POST" && url.pathname === "/api/providers") {
      facts.posts.push(request.postDataJSON());
    }
  });
  await page.goto(BASE + "/");
  await page.getByTestId("app-ready").waitFor({ timeout: 20000 });
  const before = await page.request.get(BASE + "/api/providers", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
  });
  facts.before = (await before.json()).providers[0];
  await page.getByTestId("settings-open").click();
  await page.getByTestId("provider-edit").first().click();
  await page.getByTestId("provider-form").waitFor();
  facts.tokenBoxBefore = await page.evaluate(() => ({
    value: document.querySelector('[data-testid="provider-token"]')?.value,
    placeholder: document.querySelector('[data-testid="provider-token"]')?.placeholder,
  }));
  await page.getByTestId("provider-submit").click();
  await page.getByTestId("provider-models").waitFor({ timeout: 30000 });
  facts.stage = await page.evaluate(() => ({
    selected: document.querySelector('[data-testid="provider-model-select"]')?.value,
    options: Array.from(document.querySelectorAll('[data-testid="provider-model-select"] option')).map((o) => o.value),
  }));
  await page.getByTestId("provider-model-use").click();
  await page.waitForTimeout(1200);
  const after = await page.request.get(BASE + "/api/providers", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
  });
  facts.after = (await after.json()).providers[0];
  facts.passwordInputsAfter = await page.locator('input[type="password"]').count();
  await page.screenshot({ path: path.join(OUT, "R2-19-blank-token-keep.png") });
  fs.writeFileSync(path.join(OUT, "probe5-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await ctx.close();
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
