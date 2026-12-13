import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";
const CHILD_ID = "ffffffffffffffffffffffffffffffff";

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
  await api
    .delete(`/api/sessions/${sessionId}`, {
      headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    })
    .catch(() => undefined);
  active.delete(sessionId);
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) await close(request, sessionId);
});

test("左栏按 workspace 分组、状态点、已结束可见、子会话不出现", async ({ page, request }) => {
  const workspaceA = `${process.cwd()}/.e2e/ws-list-a`;
  const workspaceB = `${process.cwd()}/.e2e/ws-list-b`;
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [
      "shell:workspaces:1",
      JSON.stringify({
        version: 1,
        workspaces: [
          {
            id: "wa",
            path: workspaceA,
            title: "A",
            defaults: { preset: "standard" },
            createdAt: "2026-12-13T00:00:00.000Z",
          },
          {
            id: "wb",
            path: workspaceB,
            title: "B",
            defaults: { preset: "standard" },
            createdAt: "2026-12-13T00:00:01.000Z",
          },
        ],
        order: ["wa", "wb"],
      }),
    ] as const,
  );
  const first = await seed(request, workspaceA);
  const newer = await seed(request, workspaceA);
  await seed(request, workspaceB);
  const ended = await seed(request, workspaceA);
  await close(request, ended);

  await page.route("**/api/sessions", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const response = await route.fetch();
    const body = (await response.json()) as { sessions: unknown[] };
    body.sessions.push({
      session_id: CHILD_ID,
      title: "子会话",
      status: "idle",
      workspace: workspaceA,
      created_at: new Date().toISOString(),
      last_seq: 0,
      turns: 0,
      parent_session_id: first,
      depth: 1,
    });
    await route.fulfill({ response, json: body });
  });

  await page.goto("/");
  await expect(page.getByTestId("app-ready")).toBeVisible();

  const groupA = page.locator(
    `[data-testid="session-group"][data-workspace="${workspaceA}"]`,
  );
  await expect(groupA).toBeVisible();
  await expect(
    page.locator(`[data-testid="session-group"][data-workspace="${workspaceB}"]`),
  ).toBeVisible();

  await expect(groupA.locator('[data-testid^="session-item-"]').first()).toHaveAttribute(
    "data-session-id",
    ended,
  );
  await expect(page.getByTestId(`session-item-${ended}`)).toHaveAttribute(
    "data-status",
    "ended",
  );
  await expect(page.getByTestId(`session-item-${newer}`)).toHaveAttribute(
    "data-status",
    "idle",
  );
  await expect(page.getByTestId(`session-item-${CHILD_ID}`)).toHaveCount(0);
});

test("新建面板空字段不发送，成功后进入该会话", async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [
      "shell:workspaces:1",
      JSON.stringify({
        version: 1,
        workspaces: [
          {
            id: "w-panel",
            path: `${process.cwd()}/.e2e/ws-panel`,
            title: "面板",
            defaults: { preset: "standard" },
            createdAt: "2026-12-13T00:00:00.000Z",
          },
        ],
        order: ["w-panel"],
      }),
    ] as const,
  );
  const bodies: unknown[] = [];
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      new URL(request.url()).pathname === "/api/sessions"
    ) {
      bodies.push(request.postDataJSON());
    }
  });
  const created = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname === "/api/sessions" &&
      response.status() === 201,
  );

  await page.goto("/");
  await page.getByTestId("new-session-custom").click();
  await page.getByTestId("field-provider").fill("mock");
  await page.getByTestId("field-fixture").fill(FIXTURE);
  await page.getByTestId("new-session-submit").click();

  const sessionId = ((await (await created).json()) as { session_id: string }).session_id;
  active.add(sessionId);

  expect(bodies[0]).toEqual({
    sandbox: "workspace-write",
    approval: "ask",
    provider: "mock",
    fixture: FIXTURE,
  });
  await expect(page.getByTestId("new-session-panel")).toHaveCount(0);
  await expect(page.getByTestId(`session-item-${sessionId}`)).toHaveAttribute(
    "data-selected",
    "true",
  );
  await expect(page.getByTestId("session-canvas")).toHaveAttribute(
    "data-session-id",
    sessionId,
  );
});

test("能力未允许时完全访问预设禁用并说明原因", async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [
      "shell:workspaces:1",
      JSON.stringify({
        version: 1,
        workspaces: [
          {
            id: "w-panel",
            path: `${process.cwd()}/.e2e/ws-panel`,
            title: "面板",
            defaults: { preset: "standard" },
            createdAt: "2026-12-13T00:00:00.000Z",
          },
        ],
        order: ["w-panel"],
      }),
    ] as const,
  );
  await page.goto("/");
  await page.getByTestId("new-session-custom").click();

  await expect(page.getByTestId("preset-standard")).toBeEnabled();
  await expect(page.getByTestId("preset-full")).toBeDisabled();
  await expect(page.getByTestId("preset-full-reason")).toContainText(
    "--allow-danger-full-access",
  );
});

test("400 信封在面板内显示", async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [
      "shell:workspaces:1",
      JSON.stringify({
        version: 1,
        workspaces: [
          {
            id: "w-panel",
            path: `${process.cwd()}/.e2e/ws-panel`,
            title: "面板",
            defaults: { preset: "standard" },
            createdAt: "2026-12-13T00:00:00.000Z",
          },
        ],
        order: ["w-panel"],
      }),
    ] as const,
  );
  await page.route("**/api/sessions", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 400,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "INVALID_ARGUMENT", detail: "请求体里有不认识的设置：bogus" },
      }),
    });
  });

  await page.goto("/");
  await page.getByTestId("new-session-custom").click();
  await page.getByTestId("field-provider").fill("mock");
  await page.getByTestId("field-fixture").fill(FIXTURE);
  await page.getByTestId("new-session-submit").click();

  await expect(page.getByTestId("new-session-api-error")).toContainText("INVALID_ARGUMENT");
  await expect(page.getByTestId("new-session-api-error")).toContainText("bogus");
});

test("删除需二次确认，成功后列表项仍在且转 ended、选中回空态", async ({
  page,
  request,
}) => {
  const sessionId = await seed(request, `${process.cwd()}/.e2e/ws-delete`);

  await page.goto("/");
  await expect(page.getByTestId(`session-item-${sessionId}`)).toBeVisible();
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("session-canvas")).toBeVisible();

  await page.getByTestId(`session-item-${sessionId}`).hover();
  await page.getByTestId(`session-menu-${sessionId}`).click();
  await page.getByTestId(`session-menu-close-${sessionId}`).click();
  await expect(page.getByTestId(`delete-confirm-${sessionId}`)).toContainText(
    "日志仍留在磁盘",
  );
  await page.getByTestId(`delete-confirm-yes-${sessionId}`).click();

  await expect(page.getByTestId(`session-item-${sessionId}`)).toHaveAttribute(
    "data-status",
    "ended",
  );
  await expect(page.getByTestId("canvas-empty")).toBeVisible();
});
