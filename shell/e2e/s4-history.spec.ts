import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import type { SessionEntry } from "../src/runtime/types";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";

const active = new Set<string>();

async function seed(api: APIRequestContext, workspace: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: { provider: "mock", fixture: FIXTURE, workspace },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function close(api: APIRequestContext, sessionId: string): Promise<void> {
  const authorization = { Authorization: `Bearer ${WEB_TOKEN}` };
  const first = await api
    .delete(`/api/sessions/${sessionId}`, { headers: authorization })
    .catch(() => null);
  if (first !== null && first.status() === 200) return;
  // 轮未收尾时 DELETE 是 409 SESSION_BUSY：取消后等它真的停下（GET 不限流），再删一次。
  await api
    .post(`/api/sessions/${sessionId}/cancel`, { headers: authorization })
    .catch(() => undefined);
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const list = await api.get("/api/sessions", { headers: authorization }).catch(() => null);
    if (list === null || list.status() !== 200) break;
    const body = (await list.json()) as { sessions: SessionEntry[] };
    const entry = body.sessions.find((item) => item.session_id === sessionId);
    if (entry === undefined || entry.status !== "running") break;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  await api
    .delete(`/api/sessions/${sessionId}`, { headers: authorization })
    .catch(() => undefined);
}

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) await close(request, sessionId);
  active.clear();
});

test("375px 中栏可用、左栏收起可打开；900px 右栏抽屉不挤压中栏", async ({ page, request }) => {
  const sessionId = await seed(request, `${process.cwd()}/.e2e/ws-s4-narrow`);
  await open(page, sessionId);
  await page.setViewportSize({ width: 375, height: 812 });
  await page.waitForTimeout(300);

  const narrowWidth = await page
    .getByTestId("canvas-scroll")
    .evaluate((node) => node.getBoundingClientRect().width);
  expect(narrowWidth).toBeGreaterThanOrEqual(300);
  await expect(page.getByTestId("session-sidebar")).toBeHidden();

  await page.getByTestId("sidebar-toggle").click();
  await expect(page.getByTestId("session-sidebar")).toBeVisible();
  await page.getByTestId("sidebar-backdrop").click({ position: { x: 340, y: 400 } });
  await expect(page.getByTestId("session-sidebar")).toBeHidden();

  await page.setViewportSize({ width: 900, height: 900 });
  const before = await page
    .getByTestId("canvas-scroll")
    .evaluate((node) => node.getBoundingClientRect().width);
  await page.getByTestId("right-rail-toggle").click();
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");
  const after = await page
    .getByTestId("canvas-scroll")
    .evaluate((node) => node.getBoundingClientRect().width);
  // 抽屉覆盖：中栏不被挤压（宽度只增不减），右栏贴住视口右缘。
  expect(Math.round(after)).toBeGreaterThanOrEqual(Math.round(before));
  const railRight = await page
    .getByTestId("right-rail")
    .evaluate((node) => Math.round(node.getBoundingClientRect().right));
  expect(railRight).toBe(900);
  await page.getByTestId("rail-backdrop").click({ position: { x: 100, y: 400 } });
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "true");

  // 1440 宽屏回归：左栏常显，右栏展开仍是占位布局（中栏变窄）。
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(page.getByTestId("session-sidebar")).toBeVisible();
  await expect(page.getByTestId("sidebar-toggle")).toBeHidden();
  const wideBefore = await page
    .getByTestId("canvas-scroll")
    .evaluate((node) => node.getBoundingClientRect().width);
  await page.getByTestId("right-rail-toggle").click();
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");
  const wideAfter = await page
    .getByTestId("canvas-scroll")
    .evaluate((node) => node.getBoundingClientRect().width);
  expect(wideAfter).toBeLessThan(wideBefore);
  await expect(page.getByTestId("rail-backdrop")).toBeHidden();
});

test("会话项命中区 ≥ 24px，输入焦点时卡片出现发丝焦点环", async ({ page, request }) => {
  const sessionId = await seed(request, `${process.cwd()}/.e2e/ws-s4-a11y`);
  await open(page, sessionId);

  const height = await page
    .getByTestId(`session-item-${sessionId}`)
    .evaluate((node) => node.getBoundingClientRect().height);
  expect(height).toBeGreaterThanOrEqual(24);

  // 原型把焦点指示放在 composer 卡片上（0.5px 发丝环），输入框本身不画 outline。
  const card = page.getByTestId("composer-card");
  const idleShadow = await card.evaluate((node) => getComputedStyle(node).boxShadow);
  await page.getByTestId("composer-input").focus();
  const focusShadow = await card.evaluate((node) => getComputedStyle(node).boxShadow);
  expect(focusShadow).not.toBe(idleShadow);
  expect(focusShadow).toContain("0.5px");
});
