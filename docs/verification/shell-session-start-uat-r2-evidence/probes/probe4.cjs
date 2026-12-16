// 独立验收探针 4：编辑态空白 token 保存的请求体（模型为何从 deepseek-reasoner 掉到 deepseek-chat）
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";
const facts = { posts: [], errors: [] };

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
    if (request.method() !== "POST") return;
    if (url.pathname === "/api/providers" || url.pathname.endsWith("/models")) {
      let body = null;
      try {
        body = request.postDataJSON();
      } catch {
        body = request.postData();
      }
      facts.posts.push({ path: url.pathname, body });
    }
  });
  page.on("response", async (response) => {
    const url = new URL(response.url());
    if (response.request().method() === "POST" && url.pathname === "/api/providers") {
      let text = null;
      try {
        text = await response.text();
      } catch {
        text = "<unreadable>";
      }
      facts.errors.push({ status: response.status(), body: text.slice(0, 400) });
    }
  });

  await page.goto(BASE + "/");
  await page.getByTestId("app-ready").waitFor({ timeout: 20000 });
  await page.getByTestId("settings-open").click();
  await page.getByTestId("settings-providers").waitFor();
  facts.before = await page.evaluate(() =>
    Array.from(document.querySelectorAll('[data-testid="provider-row"]')).map((row) =>
      row.innerText.replace(/\s+/g, " "),
    ),
  );

  await page.getByTestId("provider-row").first().getByTestId("provider-edit").click();
  await page.getByTestId("provider-form").waitFor();
  facts.formBefore = await page.evaluate(() => ({
    preset: document.querySelector('[data-testid="provider-preset"]')?.value,
    endpoint: document.querySelector('[data-testid="provider-endpoint"]')?.textContent,
    tokenPlaceholder: document.querySelector('[data-testid="provider-token"]')?.placeholder,
    modelInputs: document.querySelectorAll('[data-testid="provider-model"]').length,
    modePreset: document.querySelector('[data-testid="provider-mode-preset"]')?.getAttribute("data-active"),
  }));
  // 直接留空保存
  await page.getByTestId("provider-submit").click();
  await page.getByTestId("provider-models").waitFor({ timeout: 30000 });
  facts.modelsStage = await page.evaluate(() => ({
    options: Array.from(document.querySelectorAll('[data-testid="provider-model-select"] option')).map((o) => o.value),
    selected: document.querySelector('[data-testid="provider-model-select"]')?.value,
  }));
  await page.getByTestId("provider-model-use").click();
  await page.waitForTimeout(1200);
  facts.after = await page.evaluate(() =>
    Array.from(document.querySelectorAll('[data-testid="provider-row"]')).map((row) =>
      row.innerText.replace(/\s+/g, " "),
    ),
  );

  // preset 模式选「自定义（OpenAI 兼容）」
  const rows = page.getByTestId("provider-row");
  await rows.first().getByTestId("provider-edit").click();
  await page.getByTestId("provider-form").waitFor();
  await page.getByTestId("provider-preset").selectOption("custom");
  facts.customPresetForm = await page.evaluate(() => ({
    endpoint: document.querySelector('[data-testid="provider-endpoint"]')?.textContent,
    advancedText: document.querySelector('[data-testid="provider-endpoint"]')?.parentElement?.innerText.replace(/\s+/g, " "),
  }));
  await page.getByTestId("provider-token").fill("sk-uat-deadend-2");
  await page.getByTestId("provider-submit").click();
  await page.waitForTimeout(2000);
  facts.deadendError = await page.evaluate(
    () => document.querySelector('[data-testid="provider-error"]')?.textContent ?? null,
  );
  await page.screenshot({ path: path.join(OUT, "R2-18-edit-blank-token.png") });

  fs.writeFileSync(path.join(OUT, "probe4-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await ctx.close();
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
