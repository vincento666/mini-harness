import { mkdirSync } from "node:fs";
import { expect, test, type APIRequestContext } from "@playwright/test";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const STATIC_SESSION = "0123456789abcdef0123456789abcdef";
const ACCOUNTING_SESSION = "fedcba9876543210fedcba9876543210";
const active = new Set<string>();

test.use({ permissions: ["clipboard-read", "clipboard-write"] });

async function seed(api: APIRequestContext, name: string, fixture: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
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

/** 零协议白名单：会话头与会话项菜单不得新增请求。 */
function allowedApiRequest(rawUrl: string): boolean {
  const url = new URL(rawUrl);
  if (url.pathname === "/api/health" || url.pathname === "/api/sessions") return true;
  // 壳启动时读一次宿主侧 provider（启动引导 / 新建会话要引用它）。
  if (url.pathname === "/api/providers") return true;
  if (url.pathname === "/api/commands") return true;
  if (/^\/api\/sessions\/[^/]+\/events$/.test(url.pathname)) return true;
  if (/^\/api\/sessions\/[^/]+\/history\/events$/.test(url.pathname)) return true;
  // 已结束会话打开即自动恢复（静态夹具工作区缺失时失败回退历史）。
  if (url.pathname === `/api/sessions/${STATIC_SESSION}/resume`) return true;
  return false;
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  // 只收本文件仍活着的会话；UI 已关闭的先从集合移除，避免多打一次 DELETE 挤占变更限流。
  for (const sessionId of [...active]) {
    await request
      .delete(`/api/sessions/${sessionId}`, { headers: HEADERS })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});

test("静态会话的会话头字段与已结束行菜单", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (item) => {
    if (new URL(item.url()).pathname.startsWith("/api/")) requests.push(item.url());
  });
  // 静态夹具工作区缺失：强制自动恢复失败，保持会话为 ended 并回退历史。
  await page.route(`**/api/sessions/${STATIC_SESSION}/resume`, async (route) => {
    await route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "WORKSPACE_MISSING", detail: "恢复的工作区不存在" },
      }),
    });
  });

  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${STATIC_SESSION}`).click();
  await expect(page.getByTestId("session-header")).toBeVisible();
  await expect(page.getByTestId("canvas-current")).toHaveText("01234567");
  await expect(page.getByTestId("session-header-id")).toHaveText("01234567");
  await expect(page.getByTestId("session-header-id")).toHaveAttribute("title", STATIC_SESSION);
  await expect(page.getByTestId("session-header-workspace")).toHaveAttribute(
    "title",
    "/tmp/s3-view",
  );
  await expect(page.getByTestId("session-header-model")).toHaveText("mock/mock");
  await expect(page.getByTestId("session-header-approval")).toHaveText("询问");
  await expect(page.getByTestId("session-header-approval")).toHaveAttribute(
    "title",
    "approval=ask",
  );
  await expect(page.getByTestId("session-header-sandbox")).toHaveText("工作区可写");
  await expect(page.getByTestId("session-header-status")).toHaveAttribute("data-tone", "ended");
  await expect(page.getByTestId("session-header-status")).toHaveText("可继续");
  await expect(page.getByTestId("readonly-badge")).toHaveCount(0);
  await expect(page.getByTestId("resume-error")).toContainText("WORKSPACE_MISSING");
  // 「已结束」不再是终态：恢复失败仍可输入，续接交给发送路径。
  await expect(page.getByTestId("composer-input")).toBeEnabled();
  await expect(page.getByTestId("composer-input")).toHaveAttribute("placeholder", /输入消息/);
  await expect(page.getByTestId("composer-send")).toBeVisible();
  await expect(page.getByTestId("session-header-danger")).toHaveCount(0);

  await page.getByTestId(`session-item-${ACCOUNTING_SESSION}`).hover();
  await page.getByTestId(`session-menu-${ACCOUNTING_SESSION}`).click();
  await expect(page.getByTestId(`session-menu-copy-${ACCOUNTING_SESSION}`)).toBeVisible();
  await expect(page.getByTestId(`session-menu-close-${ACCOUNTING_SESSION}`)).toHaveCount(0);
  await expect(page.getByTestId(`session-close-${ACCOUNTING_SESSION}`)).toHaveCount(0);

  const unexpected = requests.filter((url) => !allowedApiRequest(url));
  expect(unexpected).toEqual([]);
});

test("待决审批转琥珀，批准后回空闲；会话项菜单复制与关闭", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s6-live", "e2e/fixtures/s1-tools.json");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  const item = page.getByTestId(`session-item-${sessionId}`);
  const dot = page.getByTestId(`session-status-${sessionId}`);
  const idleBox = await item.boundingBox();
  const idleDot = await dot.boundingBox();

  await page.getByTestId("composer-input").fill("写一个文件");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("approval-bar")).toBeVisible();

  await expect(dot).toHaveAttribute("data-tone", "pending");
  expect(await dot.getAttribute("class")).toContain("bg-amber-400");
  await expect(page.getByTestId(`session-status-label-${sessionId}`)).toHaveText("等待审批");
  await expect(page.getByTestId("session-header-status")).toHaveAttribute("data-tone", "pending");
  await expect(page.getByTestId("session-header-status")).toContainText("等待审批");

  const pendingBox = await item.boundingBox();
  const pendingDot = await dot.boundingBox();
  expect(pendingBox?.height).toBeCloseTo(idleBox?.height ?? -1, 1);
  expect(pendingDot?.x).toBeCloseTo(idleDot?.x ?? -1, 1);

  await page.getByTestId("approval-approve").click();
  await expect
    .poll(
      async () => {
        const response = await request.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((entry) => entry.session_id === sessionId)?.status;
      },
      { timeout: 12_000 },
    )
    .toBe("idle");
  await expect(dot).toHaveAttribute("data-tone", "idle", { timeout: 12_000 });
  await expect(page.getByTestId("session-header-status")).toHaveAttribute("data-tone", "idle", {
    timeout: 12_000,
  });

  await item.hover();
  await page.getByTestId(`session-menu-${sessionId}`).click();
  await expect(page.getByTestId(`session-menu-${sessionId}`)).toHaveAttribute(
    "aria-label",
    /会话菜单/,
  );
  await page.getByTestId(`session-menu-copy-${sessionId}`).click();
  await expect(page.getByTestId(`session-menu-panel-${sessionId}`)).toHaveCount(0);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(sessionId);

  await item.hover();
  await page.getByTestId(`session-menu-${sessionId}`).click();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId(`session-menu-panel-${sessionId}`)).toHaveCount(0);

  await item.hover();
  await page.getByTestId(`session-menu-${sessionId}`).click();
  await page.getByTestId(`session-menu-close-${sessionId}`).click();
  await expect(page.getByTestId(`delete-confirm-${sessionId}`)).toContainText("日志仍留在磁盘");
  await page.getByTestId(`delete-confirm-yes-${sessionId}`).click();
  await expect
    .poll(
      async () => {
        const response = await request.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((entry) => entry.session_id === sessionId)?.status;
      },
      { timeout: 12_000 },
    )
    .toBe("ended");
  active.delete(sessionId);
});
