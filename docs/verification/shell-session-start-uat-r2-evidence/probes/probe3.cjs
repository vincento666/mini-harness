// 独立验收探针 3：设置里的编辑态 / 留空沿用 / 两模式互斥 / 新增自定义端点拉模型列表
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";
const CUSTOM_TOKEN = "sk-uat-custom-" + Date.now().toString(16);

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
  await page.goto(BASE + "/");
  await page.getByTestId("app-ready").waitFor({ timeout: 20000 });

  const listProviders = async () => {
    const response = await page.request.get(BASE + "/api/providers", {
      headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    });
    return response.json();
  };

  await page.getByTestId("settings-open").click();
  await page.getByTestId("settings-providers").waitFor();
  facts.settingsOpen = await page.evaluate(() => ({
    rows: document.querySelectorAll('[data-testid="provider-row"]').length,
    tokenState: document.querySelector('[data-testid="provider-token-state"]')?.textContent,
    passwordInputs: document.querySelectorAll('input[type="password"]').length,
    rowText: document.querySelector('[data-testid="provider-row"]')?.innerText.replace(/\s+/g, " "),
    settingsText: document.querySelector('[data-testid="settings-panel"]')?.innerText.replace(/\s+/g, " ").slice(0, 400),
  }));
  await page.screenshot({ path: path.join(OUT, "R2-12-settings.png") });

  // 编辑态：token 不回显、留空即沿用
  await page.getByTestId("provider-edit").click();
  await page.getByTestId("provider-form").waitFor();
  facts.editState = await page.evaluate(() => ({
    tokenValue: document.querySelector('[data-testid="provider-token"]')?.value,
    tokenPlaceholder: document.querySelector('[data-testid="provider-token"]')?.placeholder,
    presetValue: document.querySelector('[data-testid="provider-preset"]')?.value,
    endpoint: document.querySelector('[data-testid="provider-endpoint"]')?.textContent,
    mode: document.querySelector('[data-testid="provider-mode-preset"]')?.getAttribute("data-active"),
    passwordInputs: document.querySelectorAll('input[type="password"]').length,
  }));
  await page.screenshot({ path: path.join(OUT, "R2-13-settings-edit.png") });

  // 切到自定义：另一侧被清空
  await page.getByTestId("provider-mode-custom").click();
  facts.exclusiveToCustom = await page.evaluate(() => ({
    baseUrl: document.querySelector('[data-testid="provider-base-url"]')?.value,
    model: document.querySelector('[data-testid="provider-model"]')?.value,
    token: document.querySelector('[data-testid="provider-token"]')?.value,
    presetSelect: document.querySelectorAll('[data-testid="provider-preset"]').length,
  }));
  await page.getByTestId("provider-base-url").fill("http://127.0.0.1:19431/v1");
  await page.getByTestId("provider-model").fill("draft-model");
  await page.getByTestId("provider-mode-preset").click();
  facts.exclusiveBackToPreset = await page.evaluate(() => ({
    baseUrlInputs: document.querySelectorAll('[data-testid="provider-base-url"]').length,
    modelInputs: document.querySelectorAll('[data-testid="provider-model"]').length,
    token: document.querySelector('[data-testid="provider-token"]')?.value,
  }));
  await page.getByTestId("provider-mode-custom").click();
  facts.exclusiveRoundTrip = await page.evaluate(() => ({
    baseUrl: document.querySelector('[data-testid="provider-base-url"]')?.value,
    model: document.querySelector('[data-testid="provider-model"]')?.value,
  }));
  await page.getByTestId("provider-mode-preset").click();

  // 预设内切换：端点跟着重填（不串值）
  await page.getByTestId("provider-preset").selectOption("openrouter");
  facts.presetSwitch = await page.evaluate(() => ({
    endpoint: document.querySelector('[data-testid="provider-endpoint"]')?.textContent,
    token: document.querySelector('[data-testid="provider-token"]')?.value,
  }));
  await page.getByTestId("provider-preset").selectOption("deepseek");

  // 留空 token 保存：沿用宿主旧 token，模型仍是 deepseek-reasoner
  await page.getByTestId("provider-submit").click();
  await page.getByTestId("provider-models").waitFor({ timeout: 30000 });
  facts.blankTokenModels = await page.evaluate(() => ({
    source: document.querySelector('[data-testid="provider-models-source"]')?.textContent,
    options: Array.from(document.querySelectorAll('[data-testid="provider-model-select"] option')).map((o) => o.value),
  }));
  await page.getByTestId("provider-model-use").click();
  await page.getByTestId("provider-form").waitFor({ state: "detached", timeout: 20000 }).catch(() => {});
  facts.afterBlankSave = await listProviders();
  await page.screenshot({ path: path.join(OUT, "R2-14-settings-after-blank-save.png") });

  // 新增自定义 provider：真端点拉模型列表
  await page.getByTestId("provider-add").click();
  await page.getByTestId("provider-form").waitFor();
  await page.getByTestId("provider-mode-custom").click();
  await page.getByTestId("provider-base-url").fill("http://127.0.0.1:19431/v1");
  await page.getByTestId("provider-model").fill("stub-model");
  await page.getByTestId("provider-token").fill(CUSTOM_TOKEN);
  await page.getByTestId("provider-submit").click();
  await page.getByTestId("provider-models").waitFor({ timeout: 30000 });
  facts.customModels = await page.evaluate(() => ({
    source: document.querySelector('[data-testid="provider-models-source"]')?.textContent,
    detail: document.querySelector('[data-testid="provider-models-detail"]')?.textContent ?? null,
    options: Array.from(document.querySelectorAll('[data-testid="provider-model-select"] option')).map((o) => o.value),
  }));
  await page.getByTestId("provider-model-select").selectOption("stub-model-2");
  await page.screenshot({ path: path.join(OUT, "R2-15-custom-models.png") });
  await page.getByTestId("provider-model-use").click();
  await page.getByTestId("provider-form").waitFor({ state: "detached", timeout: 20000 }).catch(() => {});
  facts.afterCustomSave = await listProviders();
  facts.localStorage = await page.evaluate(() => JSON.stringify(localStorage));
  await page.screenshot({ path: path.join(OUT, "R2-16-settings-two-providers.png") });

  // 预设列表里的「自定义（OpenAI 兼容）」项：preset 模式选它会怎样
  await page.getByTestId("provider-row").first().getByTestId("provider-edit").click();
  await page.getByTestId("provider-form").waitFor();
  await page.getByTestId("provider-preset").selectOption("custom");
  facts.presetCustomOption = await page.evaluate(() => ({
    endpoint: document.querySelector('[data-testid="provider-endpoint"]')?.textContent,
  }));
  await page.getByTestId("provider-token").fill("sk-uat-deadend");
  await page.getByTestId("provider-submit").click();
  await page.waitForTimeout(1500);
  facts.presetCustomOption.error = await page.evaluate(
    () => document.querySelector('[data-testid="provider-error"]')?.textContent ?? null,
  );
  await page.screenshot({ path: path.join(OUT, "R2-17-preset-custom-deadend.png") });

  fs.writeFileSync(path.join(OUT, "probe3-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await ctx.close();
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
