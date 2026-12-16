// 独立验收探针 2：视觉（chevron / 关闭按钮 / focus）+ 无令牌首开的跨相位保活 + 预设回落
const { chromium } = require("/workspace/mini-harness-q71e3tep/shell/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const BASE = "http://127.0.0.1:19445";
const OUT = "/workspace/mini-harness-q71e3tep/docs/verification/shell-session-start-uat-r2-evidence";
const WEB_TOKEN = "uat-web-token-0123456789abcdef0123";
const PRESET_TOKEN = "sk-uat-preset-" + Date.now().toString(16);

const facts = {};
const rect = (r) => ({ x: r.x, y: r.y, w: r.width, h: r.height });

(async () => {
  const browser = await chromium.launch({
    executablePath: "/opt/google/chrome/chrome",
    args: ["--no-sandbox"],
  });

  // ---------- 2a. 视觉：chevron / 关闭按钮 / focus / 1214 ----------
  {
    const ctx = await browser.newContext({ viewport: { width: 1214, height: 900 } });
    const page = await ctx.newPage();
    await page.goto(BASE + "/");
    await page.getByTestId("start-dialog").waitFor({ timeout: 20000 });
    await page.waitForTimeout(300);

    const dialog = await page.getByTestId("start-dialog").boundingBox();
    const close = await page.getByTestId("start-close").boundingBox();
    const chevronBefore = await page.evaluate(() => {
      const toggle = document.querySelector('[data-testid="provider-advanced-toggle"]');
      const svg = toggle.querySelector("svg");
      return {
        ariaExpanded: toggle.getAttribute("aria-expanded"),
        width: svg.getAttribute("width"),
        height: svg.getAttribute("height"),
        strokeWidth: svg.getAttribute("stroke-width"),
        transform: getComputedStyle(svg).transform,
        class: svg.getAttribute("class"),
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-06-start-preset-1214.png") });

    await page.getByTestId("provider-advanced-toggle").click();
    await page.waitForTimeout(250);
    const chevronAfter = await page.evaluate(() => {
      const toggle = document.querySelector('[data-testid="provider-advanced-toggle"]');
      const svg = toggle.querySelector("svg");
      return {
        ariaExpanded: toggle.getAttribute("aria-expanded"),
        transform: getComputedStyle(svg).transform,
        class: svg.getAttribute("class"),
        advancedVisible: document.querySelectorAll('[data-testid="provider-advanced"]').length,
        advancedText: document.querySelector('[data-testid="provider-advanced"]')?.innerText.replace(/\s+/g, " "),
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-07-advanced-chevron.png") });

    const closeStyle = await page.getByTestId("start-close").evaluate((el) => {
      const cs = getComputedStyle(el);
      return { borderRadius: cs.borderRadius, background: cs.backgroundColor, outline: cs.outline };
    });
    await page.getByTestId("start-close").hover();
    await page.waitForTimeout(150);
    const closeHover = await page
      .getByTestId("start-close")
      .evaluate((el) => getComputedStyle(el).backgroundColor);
    await page.screenshot({ path: path.join(OUT, "R2-08-close-hover.png") });

    await page.locator("#start-title").click();
    await page.keyboard.press("Tab");
    await page.waitForTimeout(120);
    const focusRing = await page.getByTestId("start-close").evaluate((el) => {
      const cs = getComputedStyle(el);
      return {
        focused: document.activeElement === el,
        focusVisible: el.matches(":focus-visible"),
        outline: `${cs.outlineWidth} ${cs.outlineStyle} ${cs.outlineColor}`,
        outlineOffset: cs.outlineOffset,
      };
    });
    await page.screenshot({ path: path.join(OUT, "R2-09-close-focus.png") });

    facts.visual1214 = {
      dialog: dialog ? rect(dialog) : null,
      close: close ? rect(close) : null,
      closeStyle,
      closeHover,
      focusRing,
      chevronBefore,
      chevronAfter,
    };

    // ---------- 2b. 无令牌 → 保存 provider → 模型列表（跨相位保活） ----------
    await page.evaluate(() => {
      window.__trace = [];
      const ids = [
        "provider-form",
        "provider-models",
        "app-checking",
        "start-dialog",
        "token-modal",
        "app-start",
        "app-ready",
      ];
      const t0 = performance.now();
      window.__timer = setInterval(() => {
        const snap = { t: Math.round(performance.now() - t0) };
        for (const id of ids) snap[id] = document.querySelectorAll(`[data-testid="${id}"]`).length;
        window.__trace.push(snap);
      }, 40);
    });
    facts.presetTokenMarker = PRESET_TOKEN;
    // 视觉步骤把高级展开了，收起（不影响流程，只让截图干净）
    await page.getByTestId("provider-advanced-toggle").click();
    await page.getByTestId("provider-host-token").fill(WEB_TOKEN);
    await page.getByTestId("provider-token").fill(PRESET_TOKEN);
    await page.getByTestId("provider-submit").click();

    await page.getByTestId("provider-models").waitFor({ timeout: 30000 });
    await page.evaluate(() => clearInterval(window.__timer));
    const trace = await page.evaluate(() => window.__trace);
    const firstSeen = {};
    for (const snap of trace) {
      for (const [key, value] of Object.entries(snap)) {
        if (key === "t") continue;
        if (value > 0 && firstSeen[key] === undefined) firstSeen[key] = snap.t;
      }
    }
    const missingFrames = trace.filter(
      (snap) => snap["provider-form"] === 0 && snap["provider-models"] === 0,
    ).length;
    facts.trace = {
      frames: trace.length,
      firstSeen,
      framesWithoutFormOrModels: missingFrames,
      checkingSeen: trace.some((snap) => snap["app-checking"] > 0),
      tokenModalSeen: trace.some((snap) => snap["token-modal"] > 0),
      startDialogSeen: trace.some((snap) => snap["start-dialog"] > 0),
    };
    facts.modelsStage = await page.evaluate(() => ({
      source: document.querySelector('[data-testid="provider-models-source"]')?.textContent,
      detail: document.querySelector('[data-testid="provider-models-detail"]')?.textContent ?? null,
      options: Array.from(document.querySelectorAll('[data-testid="provider-model-select"] option')).map(
        (option) => option.value,
      ),
    }));
    await page.screenshot({ path: path.join(OUT, "R2-10-preset-models.png") });

    // 选另一个模型作为默认
    const options = facts.modelsStage.options;
    const pick = options.includes("deepseek-reasoner") ? "deepseek-reasoner" : options[0];
    await page.getByTestId("provider-model-select").selectOption(pick);
    await page.getByTestId("provider-model-use").click();
    await page.getByTestId("app-ready").waitFor({ timeout: 20000 });
    await page.waitForTimeout(500);
    facts.afterSave = {
      pickedModel: pick,
      startDialog: await page.getByTestId("start-dialog").count(),
      tokenModal: await page.getByTestId("token-modal").count(),
      localStorage: await page.evaluate(() => JSON.stringify(localStorage)),
      passwordInputs: await page.locator('input[type="password"]').count(),
      inputValues: await page
        .locator("input")
        .evaluateAll((nodes) => nodes.map((node) => node.value)),
    };
    const listed = await page.request.get(BASE + "/api/providers", {
      headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    });
    facts.providersApi = { status: listed.status(), body: await listed.json() };
    facts.localHasToken =
      facts.afterSave.localStorage.includes(PRESET_TOKEN) ||
      facts.afterSave.localStorage.toLowerCase().includes("sk-uat");
    await page.screenshot({ path: path.join(OUT, "R2-11-after-preset-save.png") });
    await ctx.close();
  }

  fs.writeFileSync(path.join(OUT, "probe2-facts.json"), JSON.stringify(facts, null, 2));
  console.log(JSON.stringify(facts, null, 2));
  await browser.close();
})().catch((error) => {
  console.error("PROBE FAILED", error);
  process.exit(1);
});
