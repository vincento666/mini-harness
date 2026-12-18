import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { expandTurns, revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/session-hierarchy-dsh";
const ENABLED = process.env.SESSION_HIERARCHY_AUDIT === "1";

const PROFILES = [
  { name: "DeepSeek", provider: "deepseek", model: "deepseek-chat", base_url: "", api_key_env: "" },
  { name: "OpenAI", provider: "openai", model: "gpt-4.1", base_url: "", api_key_env: "" },
  { name: "Anthropic", provider: "anthropic", model: "claude-sonnet-4", base_url: "", api_key_env: "" },
  { name: "OpenRouter", provider: "openrouter", model: "openrouter/auto", base_url: "", api_key_env: "" },
];

// 证据截图按需生成：默认门禁不重写 docs/verification，避免每次跑测都留下脏文件。
test.skip(!ENABLED, "设置 SESSION_HIERARCHY_AUDIT=1 才生成层级与设置截图");

const active = new Set<string>();

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: {
      provider: "mock",
      fixture: "e2e/fixtures/v1-visual.json",
      workspace: `${process.cwd()}/.e2e/${name}`,
      approval: "auto",
    },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function runTurn(api: APIRequestContext, sessionId: string): Promise<void> {
  const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "开始" },
  });
  expect(sent.status()).toBe(202);
  await expect
    .poll(
      async () => {
        const response = await api.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((item) => item.session_id === sessionId)?.status ?? "missing";
      },
      { timeout: 30_000 },
    )
    .toBe("idle");
}

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
    },
    [
      TOKEN_KEY,
      WEB_TOKEN,
      SETTINGS_KEY,
      JSON.stringify({
        profiles: PROFILES,
        defaults: { preset: "standard" },
        display: { theme: "dark", showCodes: false },
        notifications: { enabled: false },
      }),
    ] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("1440 主会话层级与设置遮罩", async ({ page, request }) => {
  mkdirSync(OUT, { recursive: true });
  const sessionId = await seed(request, "ws-session-hierarchy-1440");
  await runTurn(request, sessionId);

  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, sessionId);
  await expandTurns(page);
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/hierarchy-1440.png` });

  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/settings-1440.png` });
});

/** 三处投放的宿主 provider：一家预设（品牌 mark）+ 一家自定义端点（monogram）。 */
const HOST_PROVIDERS = [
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
];

async function routeProviders(page: Page, providers: unknown[]): Promise<void> {
  await page.route("**/api/providers", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ providers }),
    });
  });
}

test("provider 图标 1440 证据：模型下拉", async ({ page }) => {
  mkdirSync(OUT, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await routeProviders(page, HOST_PROVIDERS);
  await page.goto("/");
  await revealAll(page);
  await page.locator('button[aria-label^="模型："]').click();
  await expect(page.getByTestId("model-menu")).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/provider-icons-1440.png` });
});

test("provider 图标 1440 证据：设置列表与表单头", async ({ page }) => {
  mkdirSync(OUT, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await routeProviders(page, HOST_PROVIDERS);
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await expect(page.getByTestId("provider-row")).toHaveCount(2);
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/provider-icons-settings-1440.png` });

  await page.getByTestId("provider-add").click();
  await expect(page.getByTestId("provider-form-head")).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/provider-icons-form-1440.png` });
});

test("provider 图标 1440 证据：首次启动的预设卡", async ({ page }) => {
  mkdirSync(OUT, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await routeProviders(page, []);
  // 首次启动态：没有已配 provider（beforeEach 注入的四个 profile 在这里清空）。
  await page.addInitScript(
    ([key]) => localStorage.setItem(key, JSON.stringify({
      profiles: [],
      defaults: { preset: "standard" },
      display: { theme: "dark", showCodes: false },
      notifications: { enabled: false },
    })),
    [SETTINGS_KEY] as const,
  );
  await page.goto("/");
  await revealAll(page);
  // 门户上的配置入口：没有已配 provider 时出现，点开就是首次启动那张预设卡。
  await page.getByTestId("configure-provider").click();
  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expect(page.getByTestId("provider-preset-deepseek")).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/provider-icons-start-1440.png` });
});

test("720 主会话层级与设置遮罩", async ({ page, request }) => {
  mkdirSync(OUT, { recursive: true });
  const sessionId = await seed(request, "ws-session-hierarchy-720");
  await runTurn(request, sessionId);

  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, sessionId);
  await expandTurns(page);
  // 会话在 1440 打开后再缩到 720：720 下侧栏收进抽屉，点击会话项需要先开抽屉。
  await page.setViewportSize({ width: 720, height: 900 });
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/hierarchy-720.png` });

  // 720 下侧栏收进抽屉：先打开抽屉再进设置。
  await page.getByTestId("sidebar-toggle").click();
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/settings-720.png` });
});
