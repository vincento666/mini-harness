import { expect, test, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";

const PROVIDER_SETTINGS = {
  profiles: [
    {
      name: "默认",
      provider: "mock",
      model: "",
      base_url: "",
      api_key_env: "",
      proxy: "",
    },
  ],
  defaults: { preset: "standard" },
  display: { theme: "system", showCodes: false },
  notifications: { enabled: true },
};

async function seedSettings(page: Page, settings: unknown): Promise<void> {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [SETTINGS_KEY, JSON.stringify(settings)] as const,
  );
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test("无令牌首次打开：provider 引导是首屏，令牌窗不叠加", async ({ page }) => {
  await page.addInitScript(() => localStorage.removeItem("minihns.web.token"));
  await page.goto("/");

  await expect(page.getByTestId("app-start")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expect(page.getByTestId("token-modal")).toHaveCount(0);

  await page.getByTestId("start-preset").selectOption("openrouter");
  await page.getByTestId("start-submit").click();

  await expect(page.getByTestId("token-modal")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
});

test("首次启动显示 provider 引导；提交后不再重复问", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expect(page.getByTestId("start-preset")).toHaveValue("deepseek");
  await expect(page.getByTestId("start-model")).toHaveValue("deepseek-chat");
  await expect(page.getByTestId("start-advanced")).not.toHaveAttribute("open");
  await expect(page.getByTestId("start-api-key-env")).toHaveValue("DEEPSEEK_API_KEY");
  expect(await page.locator('input[type="password"]').count()).toBe(0);

  await page.getByTestId("start-preset").selectOption("openrouter");
  await page.getByTestId("start-model").fill("");
  await page.getByTestId("start-submit").click();

  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  const stored = await page.evaluate(
    (key) => JSON.parse(localStorage.getItem(key) ?? "{}") as {
      profiles?: Array<Record<string, string>>;
    },
    SETTINGS_KEY,
  );
  expect(stored.profiles?.[0]).toMatchObject({
    provider: "openrouter",
    model: "qwen/qwen4-35b-a3b",
    base_url: "https://openrouter.ai/api/v1",
    api_key_env: "OPENROUTER_API_KEY",
  });

  await page.reload();
  await expect(page.getByTestId("app-ready")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
});

test("自定义预设缺三项时拒绝提交", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toBeVisible();

  await page.getByTestId("start-preset").selectOption("custom");
  await page.getByTestId("start-submit").click();

  await expect(page.getByTestId("start-error")).toContainText("model");
  await expect(page.getByTestId("start-dialog")).toBeVisible();
});

test("单入口新建带 settings.defaults.workspace，不弹任何表单", async ({ page }) => {
  const workspace = `${process.cwd()}/.e2e-start/ws-default`;
  await seedSettings(page, {
    ...PROVIDER_SETTINGS,
    defaults: { preset: "standard", workspace },
  });
  const bodies: unknown[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/sessions") {
      bodies.push(request.postDataJSON());
    }
  });

  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  await page.getByTestId("new-session-open").click();

  await expect
    .poll(() => bodies.length, { timeout: 15_000 })
    .toBeGreaterThan(0);
  expect(bodies[0]).toEqual({
    sandbox: "workspace-write",
    approval: "ask",
    provider: "mock",
    workspace,
  });
  await expect(page.getByTestId("new-session-dialog")).toHaveCount(0);
  await expect(page.getByTestId("new-session-panel")).toHaveCount(0);
  await expect(page.getByTestId("session-canvas")).toBeVisible();
});

test("设置页只留长期配置；没有会话运行态与密钥值输入", async ({ page }) => {
  await seedSettings(page, PROVIDER_SETTINGS);
  await page.goto("/");

  await page.getByTestId("settings-open").click();

  await expect(page.getByTestId("settings-profiles")).toBeVisible();
  await expect(page.getByTestId("settings-defaults")).toBeVisible();
  await expect(page.getByTestId("settings-display")).toBeVisible();
  await expect(page.getByTestId("settings-notifications")).toBeVisible();
  await expect(page.getByTestId("settings-host")).toHaveCount(0);
  await expect(page.getByTestId("profile-provider")).toHaveValue("mock");
  await expect(page.getByTestId("defaults-workspace")).toHaveAttribute(
    "placeholder",
    "空 = 宿主按会话自动生成",
  );
  expect(await page.locator('input[type="password"]').count()).toBe(0);
});

test("720 窄态可用", async ({ page }) => {
  await seedSettings(page, PROVIDER_SETTINGS);
  await page.setViewportSize({ width: 720, height: 900 });
  await page.goto("/");

  await expect(page.getByTestId("app-ready")).toBeVisible();
  await expect(page.getByTestId("session-sidebar")).toBeVisible();
  await expect(page.getByTestId("canvas-scroll")).toBeVisible();
});
