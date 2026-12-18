import { expect, test, type APIRequestContext } from "@playwright/test";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };

const SETTINGS = {
  profiles: [],
  defaults: { preset: "standard" },
  display: { theme: "dark", showCodes: false },
  notifications: { enabled: false },
};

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
  return ((await response.json()) as { session_id: string }).session_id;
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

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, JSON.stringify(SETTINGS)] as const,
  );
});

test("重启后落在门户，历史仍从侧栏进", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-portal-start");
  await runTurn(request, sessionId);

  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("session-canvas")).toBeVisible();

  // 重启（整页刷新）：首屏回门户，不自动恢复上次会话。
  await page.reload();
  await revealAll(page);
  await expect(page.getByTestId("canvas-empty")).toBeVisible();
  await expect(page.getByTestId("session-canvas")).toHaveCount(0);
  await expect(page.getByTestId(`session-item-${sessionId}`)).toBeVisible();

  // 历史仍从侧栏进。
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("session-canvas")).toBeVisible();

  await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS });
});
