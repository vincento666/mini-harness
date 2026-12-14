import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const FIXTURE = "e2e/fixtures/turns.json";
const SLOW_FIXTURE = "e2e/fixtures/model-switch-slow.json";
const STUB_URL = "http://127.0.0.1:19431/v1";

const SETTINGS = {
  profiles: [
    {
      name: "桩端点 B",
      provider: "openai",
      model: "stub-model",
      base_url: STUB_URL,
      api_key_env: "MINIHNS_E2E_KEY",
      proxy: "",
      window: 32000,
      reserve: 2048,
    },
    {
      name: "缺密钥",
      provider: "openai",
      model: "stub-model",
      base_url: STUB_URL,
      api_key_env: "MINIHNS_E2E_UNSET_KEY",
      proxy: "",
    },
  ],
  defaults: { preset: "standard" },
  display: { theme: "system", showCodes: false },
  notifications: { enabled: true },
};

const active = new Set<string>();

async function seed(api: APIRequestContext, name: string, fixture: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: {
      provider: "mock",
      fixture,
      approval: "auto",
      workspace: `${process.cwd()}/.e2e/${name}`,
    },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function open(
  page: Page,
  api: APIRequestContext,
  name: string,
  fixture: string,
): Promise<string> {
  const sessionId = await seed(api, name, fixture);
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("composer-input")).toBeEnabled();
  return sessionId;
}

async function send(page: Page, text: string): Promise<void> {
  const input = page.getByTestId("composer-input");
  await input.fill(text);
  await input.press("Enter");
}

async function pickProfile(page: Page, name: string): Promise<void> {
  await page.getByTestId("model-select").click();
  await page.getByTestId("model-option").filter({ hasText: name }).click();
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, JSON.stringify(settings));
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, SETTINGS] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request
      .delete(`/api/sessions/${sessionId}`, {
        headers: { Authorization: `Bearer ${WEB_TOKEN}` },
      })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});

test("切换后下一轮生效：回答来自新端点，待生效标记消失", async ({ page, request }) => {
  const sessionId = await open(page, request, "ws-switch", FIXTURE);

  const modelPosts: string[] = [];
  const sessionPosts: string[] = [];
  page.on("request", (sent) => {
    if (sent.method() !== "POST") return;
    if (sent.url().endsWith("/model")) modelPosts.push(sent.url());
    if (sent.url().endsWith("/api/sessions")) sessionPosts.push(sent.url());
  });

  await send(page, "第一句");
  await expect(page.getByTestId("message-row").filter({ hasText: "mock 回答" })).toHaveCount(1);

  await pickProfile(page, "桩端点 B");
  await expect(page.getByTestId("model-pending")).toBeVisible();

  await send(page, "第二句");
  await expect(page.locator('[data-testid="message-row"]').filter({ hasText: "B 的回答" })).toHaveCount(1);
  await expect(page.getByTestId("model-pending")).toHaveCount(0);

  expect(modelPosts).toHaveLength(1);
  expect(sessionPosts).toHaveLength(0);
  expect(sessionId).not.toBe("");
});

test("运行中切换不打断当前轮，下一轮才用新模型", async ({ page, request }) => {
  await open(page, request, "ws-switch-running", SLOW_FIXTURE);

  await send(page, "跑一轮");
  await expect(page.getByTestId("model-select")).toBeEnabled();
  await pickProfile(page, "桩端点 B");
  await expect(page.getByTestId("model-pending")).toBeVisible();

  await expect(
    page.getByTestId("message-row").filter({ hasText: "A 的第二段" }),
  ).toHaveCount(1);
  // 当前轮仍来自 A，所以「待生效」继续挂着，直到下一轮真的发出请求。
  await expect(page.getByTestId("model-pending")).toBeVisible();

  await send(page, "再一轮");
  await expect(
    page.getByTestId("message-row").filter({ hasText: "B 的回答" }),
  ).toHaveCount(1);
  await expect(page.getByTestId("model-pending")).toHaveCount(0);
});

test("切换失败不回落：显示原因、保留原模型、只发一次请求", async ({ page, request }) => {
  await open(page, request, "ws-switch-failure", FIXTURE);

  const modelPosts: string[] = [];
  const sessionPosts: string[] = [];
  page.on("request", (sent) => {
    if (sent.method() !== "POST") return;
    if (sent.url().endsWith("/model")) modelPosts.push(sent.url());
    if (sent.url().endsWith("/api/sessions")) sessionPosts.push(sent.url());
  });

  await pickProfile(page, "缺密钥");
  await expect(page.getByTestId("model-error")).toContainText("MODEL_UNAVAILABLE");
  await expect(page.getByTestId("model-label")).toHaveText("mock");
  await expect(page.getByTestId("model-pending")).toHaveCount(0);

  expect(modelPosts).toHaveLength(1);
  expect(sessionPosts).toHaveLength(0);
});
