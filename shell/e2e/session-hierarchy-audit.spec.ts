import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { expandTurns, revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/session-hierarchy-dsh";
const ENABLED = process.env.SESSION_HIERARCHY_AUDIT === "1";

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
        profiles: [],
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
