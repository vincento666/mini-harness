import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const FIXTURE = "e2e/fixtures/turns.json";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };

const active = new Set<string>();

const SETTINGS = {
  profiles: [],
  defaults: { preset: "standard" },
  display: { theme: "dark", showCodes: false },
  notifications: { enabled: false },
};

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture: FIXTURE, workspace: `${process.cwd()}/.e2e/${name}` },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

test.beforeEach(async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, JSON.stringify(SETTINGS)] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("设置浮窗：不透明遮罩铺满视口、层级高于侧栏与会话区、点遮罩与 Esc 关闭", async ({
  page,
  request,
}) => {
  const sessionId = await seed(request, "ws-settings-overlay");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("composer-input")).toBeEnabled();

  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  const scrim = page.getByTestId("dialog-scrim");
  await expect(scrim).toBeVisible();

  // 1) 铺满视口。
  expect(await scrim.boundingBox()).toEqual({ x: 0, y: 0, width: 1440, height: 900 });

  // 2) 固定定位、不透明；层级高于侧栏、主会话列与画布。
  const scrimStyle = await scrim.evaluate((element) => {
    const style = getComputedStyle(element);
    const rgba = style.backgroundColor.match(/[\d.]+/g)?.map(Number) ?? [];
    return {
      position: style.position,
      z: Number(style.zIndex),
      alpha: rgba.length === 4 ? rgba[3]! : 1,
    };
  });
  expect(scrimStyle.position).toBe("fixed");
  expect(scrimStyle.alpha).toBe(1);
  const below = await page.evaluate(() => {
    const z = (selector: string) => {
      const node = document.querySelector<HTMLElement>(selector);
      return node === null ? 0 : Number(getComputedStyle(node).zIndex) || 0;
    };
    return {
      sidebar: z(".sidebar"),
      main: z(".main"),
      canvas: z('[data-testid="session-canvas"]'),
    };
  });
  expect(scrimStyle.z).toBeGreaterThan(below.sidebar);
  expect(scrimStyle.z).toBeGreaterThan(below.main);
  expect(scrimStyle.z).toBeGreaterThan(below.canvas);

  // 3) 浮窗居中在遮罩之上，底层内容被遮罩盖住。
  const card = page.getByTestId("settings-dialog");
  const cardBox = await card.boundingBox();
  expect(cardBox).not.toBeNull();
  expect(Math.abs(cardBox!.x + cardBox!.width / 2 - 720)).toBeLessThanOrEqual(1);
  expect(Math.abs(cardBox!.y + cardBox!.height / 2 - 450)).toBeLessThanOrEqual(1);

  // 4) 点遮罩关闭。
  await scrim.click({ position: { x: 6, y: 6 } });
  await expect(page.getByTestId("dialog-scrim")).toHaveCount(0);

  // 5) 重新打开后 Esc 关闭。
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("dialog-scrim")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("dialog-scrim")).toHaveCount(0);
});
