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

test("composer 工作区切换：门户里选的分组就是落点，会话里切换会开新会话（UAT-B2）", async ({
  page,
  request,
}) => {
  const workspace = `${process.cwd()}/.e2e/ws-b2-composer`;
  const bodies: Array<Record<string, unknown>> = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && new URL(sent.url()).pathname === "/api/sessions") {
      bodies.push(sent.postDataJSON() as Record<string, unknown>);
    }
  });

  await page.goto("/");
  await expect(page.getByTestId("app-ready")).toBeVisible();
  await page.getByTestId("new-workspace-open").click();
  await page.getByTestId("new-workspace-path").fill(workspace);
  await page.getByTestId("new-workspace-title").fill("工作区B2");
  await page.getByTestId("new-workspace-submit").click();

  // 门户：composer 的 + 菜单里选分组，下一条消息建出来的会话就落在该工作区。
  await page.getByTestId("composer-more").click();
  await page.getByTestId("workspace-select").click();
  await page.getByTestId("workspace-option").filter({ hasText: "工作区B2" }).click();
  await page.getByTestId("composer-more").click();
  await expect(page.getByTestId("workspace-label")).toHaveText("工作区B2");
  await page.keyboard.press("Escape");

  const first = await createdAfter(page, async () => {
    await page.getByTestId("composer-input").fill("在工作区里跑");
    await page.getByTestId("composer-send").click();
  });
  expect(bodies.at(-1)?.workspace).toBe(workspace);

  // 会话里：切换分组 = 在该分组开一个新会话（宿主的工作区在建会话时固定）。
  await expect(page.getByTestId(`session-item-${first}`)).toHaveAttribute("data-selected", "true");
  await page.getByTestId("composer-more").click();
  await page.getByTestId("workspace-select").click();
  const current = page.getByTestId("workspace-option").filter({ hasText: "工作区B2" });
  await expect(current).toHaveAttribute("data-active", "true");
  const second = await createdAfter(page, async () => {
    await page.getByTestId("workspace-option-ungrouped").click();
  });
  expect("workspace" in (bodies.at(-1) ?? {})).toBe(false);

  for (const sessionId of [first, second]) {
    await request
      .delete(`/api/sessions/${sessionId}`, {
        headers: { Authorization: `Bearer ${WEB_TOKEN}` },
      })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});
