import { mkdirSync } from "node:fs";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const STATIC_SESSION = "0123456789abcdef0123456789abcdef";
const active = new Set<string>();

interface CapturedNotification {
  title: string;
  body?: string;
  tag?: string;
}

async function seed(api: APIRequestContext, name: string, fixture: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e-p15/${name}`;
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

/** 注入通知替身与可切换的可见性/焦点；初始 hidden=true 模拟页面不在最前。 */
async function installNotifications(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const captured: CapturedNotification[] = [];
    (window as unknown as { __notifications: CapturedNotification[] }).__notifications = captured;
    class FakeNotification {
      static permission = "granted";
      static requestPermission = async () => "granted";
      title: string;
      body?: string;
      tag?: string;
      onclick: (() => void) | null = null;
      constructor(title: string, options: NotificationOptions = {}) {
        this.title = title;
        this.body = options.body;
        this.tag = options.tag;
        captured.push(this);
      }
      click(): void {
        this.onclick?.();
      }
    }
    (window as unknown as { Notification: unknown }).Notification = FakeNotification;
    let hidden = true;
    (window as unknown as { __setHidden: (value: boolean) => void }).__setHidden = (value) => {
      hidden = value;
    };
    Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
    Object.defineProperty(document, "hasFocus", { configurable: true, value: () => !hidden });
  });
}

function notifications(page: Page): Promise<CapturedNotification[]> {
  return page.evaluate(
    () => (window as unknown as { __notifications?: CapturedNotification[] }).__notifications ?? [],
  );
}

function setVisible(page: Page): Promise<void> {
  return page.evaluate(() => {
    (window as unknown as { __setHidden: (value: boolean) => void }).__setHidden(false);
  });
}

async function waitIdle(api: APIRequestContext, sessionId: string): Promise<void> {
  await expect
    .poll(
      async () => {
        const response = await api.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((entry) => entry.session_id === sessionId)?.status;
      },
      { timeout: 12_000 },
    )
    .toBe("idle");
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("后台通知、静默基线、前台静默与窄屏审批", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-p15-notify", "e2e/fixtures/p15-two-turns.json");
  await installNotifications(page);
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();

  // 1) 后台审批与轮结束各一条通知。
  await page.getByTestId("composer-input").fill("写第一个文件");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("approval-bar")).toBeVisible();
  await expect.poll(async () => (await notifications(page)).length, { timeout: 12_000 }).toBe(1);
  const approval = (await notifications(page))[0];
  expect(approval.title.trim()).not.toBe("");
  expect(approval.body).toContain("需要审批");
  expect(approval.tag).toBe(`${sessionId}:approval`);

  await page.getByTestId("approval-approve").click();
  await expect.poll(async () => (await notifications(page)).length, { timeout: 12_000 }).toBe(2);
  const finished = (await notifications(page))[1];
  expect(finished.body).toBe("本轮已完成");
  expect(finished.tag).toBe(`${sessionId}:turn-end`);

  // 2) 点击通知选中对应会话。
  await page.getByTestId(`session-item-${STATIC_SESSION}`).hover();
  await page.getByTestId(`session-item-${STATIC_SESSION}`).click();
  await expect(page.getByTestId("session-header-id")).toHaveText("01234567");
  await page.evaluate(() => {
    (window as unknown as { __notifications: Array<{ click: () => void }> }).__notifications[0].click();
  });
  await expect(page.getByTestId("session-header-id")).toHaveText(sessionId.slice(0, 8));

  // 3) 刷新建立静默基线：历史零通知；新一轮仍能提醒。
  await page.reload();
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("session-header-id")).toHaveText(sessionId.slice(0, 8));
  await page.waitForTimeout(2_000);
  expect(await notifications(page)).toEqual([]);

  await page.getByTestId("composer-input").fill("再写第二个文件");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("approval-bar")).toBeVisible();
  await expect.poll(async () => (await notifications(page)).length, { timeout: 12_000 }).toBe(1);
  expect((await notifications(page))[0].body).toContain("需要审批");

  // 4) 切回前台后不再提醒。
  await setVisible(page);
  await page.waitForTimeout(1_000);
  expect(await notifications(page)).toHaveLength(1);

  // 5) 375px 下审批条与左栏状态点可用。
  await page.setViewportSize({ width: 375, height: 812 });
  const bar = await page.getByTestId("approval-bar").boundingBox();
  expect((bar?.x ?? 0) + (bar?.width ?? 0)).toBeLessThanOrEqual(375.5);
  for (const id of ["approval-approve", "approval-deny"]) {
    const box = await page.getByTestId(id).boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
    expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(375.5);
  }

  await page.getByTestId("sidebar-toggle").click();
  const row = page.getByTestId(`session-item-${sessionId}`);
  await expect(row).toBeVisible();
  await expect(page.getByTestId(`session-status-${sessionId}`)).toBeVisible();
  expect(await row.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(1);

  // 遮罩铺满视口，中心点落在侧栏上；点右侧空白处关闭。
  await page.getByTestId("sidebar-backdrop").click({ position: { x: 370, y: 400 } });
  await expect(page.getByTestId("sidebar-backdrop")).toHaveCount(0);
  await page.getByTestId("approval-approve").click();
  await waitIdle(request, sessionId);
  await page.waitForTimeout(1_000);
  expect(await notifications(page)).toHaveLength(1);
});
