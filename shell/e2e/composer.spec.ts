import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";

const active = new Set<string>();

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: { provider: "mock", fixture: FIXTURE, workspace: `${process.cwd()}/.e2e/${name}` },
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

test("空白不发，Enter 发送，Shift+Enter 换行", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-composer");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  const posts: string[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && sent.url().includes("/messages")) {
      posts.push(sent.url());
    }
  });

  const input = page.getByTestId("composer-input");
  await expect(input).toBeEnabled();
  await input.fill("   ");
  await input.press("Enter");
  await expect(page.getByTestId("pending-message")).toHaveCount(0);
  expect(posts).toEqual([]);

  await input.fill("第一行");
  await input.press("Shift+Enter");
  await expect(input).toHaveValue("第一行\n");

  await input.press("Enter");
  await expect(
    page.locator('[data-testid="pending-message"], [data-testid="message-row"]').filter({
      hasText: "第一行",
    }),
  ).toHaveCount(1);
  await expect(input).toHaveValue("");
});

test("429 SESSION_BUSY 显示上一条还在跑并保留草稿", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-busy");
  await page.route("**/api/sessions/*/messages", (route) =>
    route.fulfill({
      status: 429,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "SESSION_BUSY", detail: "会话的待跑队列已满" },
      }),
    }),
  );

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  const input = page.getByTestId("composer-input");
  await input.fill("草稿");
  await input.press("Enter");

  await expect(page.getByTestId("composer-error")).toContainText("上一条还在跑");
  await expect(input).toHaveValue("草稿");
});

test("queued: true 显示已排队且不丢消息", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-queued");
  await page.route("**/api/sessions/*/messages", (route) =>
    route.fulfill({
      status: 202,
      contentType: "application/json",
      body: JSON.stringify({ turn_id: null, cursor: 3, queued: true }),
    }),
  );

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  const input = page.getByTestId("composer-input");
  await input.fill("排队消息");
  await input.press("Enter");

  await expect(page.getByTestId("pending-message")).toContainText("排队消息");
  await expect(page.getByTestId("pending-queued")).toHaveText("已排队");
});

test("已结束会话 Composer 禁用并说明只读", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-ended");
  await close(request, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await expect(page.getByTestId("composer-ended")).toContainText("会话已结束（只读）");
  await expect(page.getByTestId("composer-input")).toBeDisabled();
  // 只读态不出现发送/停止按钮，唯一主动作是「继续此会话」（S4 spec）。
  await expect(page.getByTestId("composer-send")).toHaveCount(0);
  await expect(page.getByTestId("composer-stop")).toHaveCount(0);
});
