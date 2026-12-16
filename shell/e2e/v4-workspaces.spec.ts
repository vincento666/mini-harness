import { expect, test } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const WORKSPACES_KEY = "shell:workspaces:1";

const active = new Set<string>();

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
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

async function createdAfter(
  page: import("@playwright/test").Page,
  action: () => Promise<void>,
): Promise<string> {
  const waiting = page.waitForResponse(
    (candidate) =>
      candidate.request().method() === "POST" &&
      new URL(candidate.url()).pathname === "/api/sessions" &&
      candidate.status() === 201,
  );
  await action();
  const response = await waiting;
  const sessionId = ((await response.json()) as { session_id: string }).session_id;
  active.add(sessionId);
  return sessionId;
}

test("工作区零表单新建、选中态刷新保留、移除只解绑", async ({ page }) => {
  const workspace = `${process.cwd()}/.e2e/ws-v4-a`;
  const bodies: Array<Record<string, unknown>> = [];
  const deletes: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/sessions") {
      bodies.push(request.postDataJSON() as Record<string, unknown>);
    }
    if (request.method() === "DELETE" && new URL(request.url()).pathname.startsWith("/api/sessions/")) {
      deletes.push(request.url());
    }
  });

  await page.goto("/");
  await expect(page.getByTestId("app-ready")).toBeVisible();

  // 建工作区：标题行「新建分组」浮窗，零工作区也能直接建。
  await page.getByTestId("new-workspace-open").click();
  await expect(page.getByTestId("new-workspace-panel")).toBeVisible();
  await page.getByTestId("new-workspace-path").fill(workspace);
  await page.getByTestId("new-workspace-title").fill("工作区A");
  await page.getByTestId("new-workspace-submit").click();
  await expect(page.getByTestId("new-workspace-dialog")).toHaveCount(0);

  const group = page
    .getByTestId("session-group")
    .filter({ has: page.getByTitle(workspace) });
  await expect(group).toBeVisible();

  // 唯一入口：先选工作区，再点顶部「新建会话」，请求体带 workspace。
  await group.getByTitle(workspace).click();
  const first = await createdAfter(page, async () => {
    await page.getByTestId("new-session-open").click();
  });
  expect(bodies.at(-1)?.workspace).toBe(workspace);
  await expect(page.getByTestId("composer-input")).toBeFocused();
  await expect(group.locator('[data-testid^="new-session-in-"]')).toHaveCount(0);

  // 选中态跨刷新保留（点组头已把 lastSelectedWorkspaceId 落盘）。
  await group.getByTitle(workspace).click();
  await page.reload();
  await expect(page.getByTestId("app-ready")).toBeVisible();
  const reloaded = page.getByTestId("session-group").filter({ has: page.getByTitle(workspace) });
  await expect(reloaded.getByTitle(workspace)).toHaveAttribute("data-selected", "true");
  const persisted = await page.evaluate(
    (key) => JSON.parse(localStorage.getItem(key) ?? "{}") as Record<string, unknown>,
    WORKSPACES_KEY,
  );
  expect(Array.isArray(persisted.workspaces)).toBe(true);
  expect((persisted.workspaces as unknown[]).length).toBe(1);

  // 点「未分组」组头取消选中，顶部「新会话」的请求体不带 workspace。
  await page.getByTestId("workspace-select-ungrouped").click();
  const second = await createdAfter(page, () => page.getByTestId("new-session-open").click());
  expect("workspace" in (bodies.at(-1) ?? {})).toBe(false);

  // 移除工作区：只解绑，不发 DELETE，会话回到「未分组」。
  await reloaded.hover();
  await reloaded.locator('[data-testid^="workspace-menu-"]').click();
  await reloaded.locator('[data-testid^="workspace-remove-"]').click();
  await expect(page.getByTitle(workspace)).toHaveCount(0);
  const ungrouped = page.locator('[data-testid="session-group"][data-ungrouped="true"]');
  await expect(ungrouped.getByTestId(`session-item-${first}`)).toBeVisible();
  await expect(ungrouped.getByTestId(`session-item-${second}`)).toBeVisible();
  expect(deletes).toEqual([]);
});
