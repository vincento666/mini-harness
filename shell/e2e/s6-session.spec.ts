import { mkdirSync } from "node:fs";
import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const active = new Set<string>();

test.use({ permissions: ["clipboard-read", "clipboard-write"] });

async function seed(
  api: APIRequestContext,
  name: string,
  fixture: string,
  extra: Record<string, string> = {},
): Promise<{ sessionId: string; workspace: string }> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, ...extra },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return { sessionId: body.session_id, workspace };
}

async function closeSession(api: APIRequestContext, sessionId: string): Promise<void> {
  await api
    .delete(`/api/sessions/${sessionId}`, { headers: HEADERS })
    .catch(() => undefined);
  active.delete(sessionId);
}

/** 零协议白名单：会话头与会话项菜单不得新增请求。 */
function allowedApiRequest(rawUrl: string): boolean {
  const url = new URL(rawUrl);
  if (url.pathname === "/api/health" || url.pathname === "/api/sessions") return true;
  if (url.pathname === "/api/commands") return true;
  if (/^\/api\/sessions\/[^/]+\/events$/.test(url.pathname)) return true;
  if (/^\/api\/sessions\/[^/]+\/history\/events$/.test(url.pathname)) return true;
  return false;
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) await closeSession(request, sessionId);
});

test("会话头显示会话事实且零新增请求", async ({ page, request }) => {
  const { sessionId, workspace } = await seed(request, "ws-s6-header", "e2e/fixtures/turns.json");
  const requests: string[] = [];
  page.on("request", (item) => {
    if (new URL(item.url()).pathname.startsWith("/api/")) requests.push(item.url());
  });

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  const header = page.getByTestId("session-header");
  await expect(header).toBeVisible();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
  await expect(page.getByTestId("session-header-id")).toHaveText(sessionId.slice(0, 8));
  await expect(page.getByTestId("session-header-id")).toHaveAttribute("title", sessionId);
  await expect(page.getByTestId("session-header-workspace")).toHaveAttribute("title", workspace);
  // mock 没有 endpoint，`session/start` 不写 model：按缺失显示 —，不用默认值补。
  await expect(page.getByTestId("session-header-model")).toHaveText("—");
  await expect(page.getByTestId("session-header-approval")).toHaveText("询问");
  await expect(page.getByTestId("session-header-approval")).toHaveAttribute(
    "title",
    "approval=ask",
  );
  await expect(page.getByTestId("session-header-sandbox")).toHaveText("工作区可写");
  await expect(page.getByTestId("session-header-sandbox")).toHaveAttribute(
    "title",
    "sandbox=workspace-write",
  );
  await expect(page.getByTestId("session-header-status")).toHaveAttribute("data-tone", "idle");
  await expect(page.getByTestId("session-header-danger")).toHaveCount(0);

  const unexpected = requests.filter((url) => !allowedApiRequest(url));
  expect(unexpected).toEqual([]);
});

test("待决审批转琥珀，批准后回到空闲；行高与状态点横坐标不变", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-s6-pending", "e2e/fixtures/s1-tools.json");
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
  await expect(page.getByTestId(`session-status-label-${sessionId}`)).toHaveText("等待审批");
  await expect(page.getByTestId("session-header-status")).toHaveAttribute(
    "data-tone",
    "pending",
  );
  await expect(page.getByTestId("session-header-status")).toContainText("等待审批");

  const pendingBox = await item.boundingBox();
  const pendingDot = await dot.boundingBox();
  expect(pendingBox?.height).toBeCloseTo(idleBox?.height ?? -1, 1);
  expect(pendingDot?.x).toBeCloseTo(idleDot?.x ?? -1, 1);

  await page.getByTestId("approval-approve").click();
  await expect
    .poll(async () => {
      const response = await request.get("/api/sessions", { headers: HEADERS });
      const body = (await response.json()) as {
        sessions: Array<{ session_id: string; status: string }>;
      };
      return body.sessions.find((entry) => entry.session_id === sessionId)?.status;
    }, { timeout: 12_000 })
    .toBe("idle");
  await expect(dot).toHaveAttribute("data-tone", "idle", { timeout: 12_000 });
  await expect(page.getByTestId("session-header-status")).toHaveAttribute("data-tone", "idle", {
    timeout: 12_000,
  });
});

test("会话项菜单：复制完整 id、关闭需确认、Esc 关闭", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-s6-menu", "e2e/fixtures/turns.json");
  await page.goto("/");
  const item = page.getByTestId(`session-item-${sessionId}`);
  await item.hover();
  await page.getByTestId(`session-menu-${sessionId}`).click();
  await expect(page.getByTestId(`session-menu-${sessionId}`)).toHaveAttribute(
    "aria-label",
    /会话菜单/,
  );

  await page.getByTestId(`session-menu-copy-${sessionId}`).click();
  await expect(page.getByTestId(`session-menu-panel-${sessionId}`)).toHaveCount(0);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(sessionId);

  await item.click();
  await expect(page.getByTestId("session-canvas")).toBeVisible();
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
    .poll(async () => {
      const response = await request.get("/api/sessions", { headers: HEADERS });
      const body = (await response.json()) as {
        sessions: Array<{ session_id: string; status: string }>;
      };
      return body.sessions.find((entry) => entry.session_id === sessionId)?.status;
    }, { timeout: 12_000 })
    .toBe("ended");
  await expect(page.getByTestId(`session-close-${sessionId}`)).toHaveCount(0);
});

test("已结束行的会话菜单只剩复制", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-s6-ended", "e2e/fixtures/turns.json");
  await closeSession(request, sessionId);

  await page.goto("/");
  const item = page.getByTestId(`session-item-${sessionId}`);
  await item.hover();
  await page.getByTestId(`session-menu-${sessionId}`).click();
  await expect(page.getByTestId(`session-menu-copy-${sessionId}`)).toBeVisible();
  await expect(page.getByTestId(`session-menu-close-${sessionId}`)).toHaveCount(0);
});
