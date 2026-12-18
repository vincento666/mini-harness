import { expect, test } from "@playwright/test";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";

const PROFILES = [
  { name: "DeepSeek", provider: "deepseek", model: "deepseek-chat", base_url: "", api_key_env: "" },
  { name: "OpenAI", provider: "openai", model: "gpt-4.1", base_url: "", api_key_env: "" },
  { name: "Anthropic", provider: "anthropic", model: "claude-sonnet-4", base_url: "", api_key_env: "" },
  { name: "OpenRouter", provider: "openrouter", model: "openrouter/auto", base_url: "", api_key_env: "" },
];

const SETTINGS = {
  profiles: PROFILES,
  defaults: { preset: "standard" },
  display: { theme: "dark", showCodes: false },
  notifications: { enabled: false },
};

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, JSON.stringify(SETTINGS)] as const,
  );
  // 设置列表用注入的 provider，避免污染宿主全局状态。
  await page.route("**/api/providers", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        providers: [
          {
            id: "p-e2e",
            mode: "preset",
            preset: "deepseek",
            provider: "deepseek",
            base_url: "https://api.deepseek.com",
            model: "deepseek-chat",
            proxy: "",
            has_token: true,
            default: true,
            vision: false,
          },
          {
            id: "p-lab",
            mode: "custom",
            preset: "",
            provider: "openai",
            base_url: "https://lab.example.com/v1",
            model: "lab-large",
            proxy: "",
            has_token: true,
            default: false,
            vision: false,
          },
        ],
      }),
    });
  });
});

test("三处 provider 图标：模型下拉、设置列表与表单头、自定义 monogram", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await revealAll(page);

  // 1) composer 模型下拉每行：预设品牌 mark 16px；自定义 provider 走主机名 monogram。
  await page.locator('button[aria-label^="模型："]').click();
  const menu = page.getByTestId("model-menu");
  await expect(menu).toBeVisible();
  const rows = await menu.getByTestId("model-option").evaluateAll((items) =>
    items.map((row) => {
      const icon = row.querySelector('[data-testid="provider-icon"]');
      return {
        label: row.textContent ?? "",
        kind: icon?.getAttribute("data-kind"),
        brand: icon?.getAttribute("data-brand"),
        // brand 是 svg（width 属性），monogram 是 span（内联 style）——都量到 16px。
        width: icon === null ? null : getComputedStyle(icon).width,
        text: icon?.textContent ?? "",
      };
    }),
  );
  const brands = rows.filter((row) => row.kind === "brand");
  expect(brands.map((row) => row.brand)).toEqual(
    expect.arrayContaining(["deepseek", "openai", "anthropic", "openrouter"]),
  );
  for (const row of rows) {
    expect(row.kind, row.label).not.toBeNull();
    expect(row.width, row.label).toBe("16px");
  }
  // 自定义端点没有可商用 mark：主机名首字母 + 哈希配色。
  const custom = rows.find((row) => row.kind === "monogram");
  expect(custom?.brand).toBe("custom");
  expect(custom?.text).toBe("L");
  await page.keyboard.press("Escape");

  // 2) 设置里的 provider 列表与表单头：预设行走品牌 mark，自定义端点行走 monogram。
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  const rowsInSettings = page.getByTestId("provider-row");
  await expect(rowsInSettings).toHaveCount(2);
  const presetRow = rowsInSettings.filter({ hasText: "DeepSeek" });
  await expect(presetRow.getByTestId("provider-icon")).toHaveAttribute("data-brand", "deepseek");
  await expect(presetRow.getByTestId("provider-icon")).toHaveAttribute("width", "16");
  const customRow = rowsInSettings.filter({ hasText: "自定义端点" });
  await expect(customRow.getByTestId("provider-icon")).toHaveAttribute("data-kind", "monogram");
  await expect(customRow.getByTestId("provider-icon")).toHaveText("L");

  await page.getByTestId("provider-add").click();
  await expect(
    page.getByTestId("provider-form-head").getByTestId("provider-icon"),
  ).toHaveAttribute("data-brand", "deepseek");

  // 3) 自定义 provider 用 monogram，不再是品牌图标。
  await page.getByTestId("provider-mode-custom").click();
  const monogram = page.getByTestId("provider-form-head").getByTestId("provider-icon");
  await expect(monogram).toHaveAttribute("data-kind", "monogram");
  await expect(monogram).toHaveAttribute("data-brand", "custom");
  await expect(monogram).toHaveText("自");
});
