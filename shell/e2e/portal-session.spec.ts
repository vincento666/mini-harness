// 门户 → 会话：首条消息自动建会话、渲染、侧栏出现条目，宿主用模型总结标题且不进消息流。
import { expect, test, type Page, type Response } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const auth = { Authorization: `Bearer ${WEB_TOKEN}` };
// 宿主默认 mock fixture 的回复；标题请求用独立实例，同样从第 0 条读起。
const MODEL_REPLY = "你好，我是 mock 回答";

const created = new Set<string>();

/** 注入来源（技能目录、工作区契约）不是人发的消息：只数人类发言。 */
const INJECTED_SOURCES = new Set(["skill-catalog", "workspace-instructions"]);

/** SSE 历史里按事件类型计数；`user/message` 只数人发的那条。 */
function countEvents(body: string, type: string): number {
  return body
    .split("\n")
    .filter((line) => line.startsWith("data: "))
    .map((line) => JSON.parse(line.slice(6)) as { type: string; payload?: { source?: unknown } })
    .filter((event) => {
      if (event.type !== type) return false;
      if (type !== "user/message") return true;
      const source = event.payload?.source;
      return typeof source !== "string" || !INJECTED_SOURCES.has(source);
    }).length;
}

async function createResponse(page: Page): Promise<Response> {
  return page.waitForResponse(
    (item) =>
      item.request().method() === "POST" &&
      new URL(item.url()).pathname === "/api/sessions",
  );
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...created]) {
    await request
      .delete(`/api/sessions/${sessionId}`, { headers: auth })
      .catch(() => undefined);
    created.delete(sessionId);
  }
});

test("门户回车：建会话、首条消息上屏、侧栏出现条目并换成模型标题", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("canvas-empty")).toBeVisible();

  const titleRequests: string[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && new URL(sent.url()).pathname.endsWith("/title")) {
      titleRequests.push(sent.url());
    }
  });

  const pendingCreate = createResponse(page);
  const input = page.getByTestId("composer-input");
  await input.fill("请帮我修复登录崩溃");
  await input.press("Enter");

  const sessionId = ((await (await pendingCreate).json()) as { session_id: string }).session_id;
  created.add(sessionId);

  // 侧栏条目立刻出现；主区从门户切到会话布局。
  const item = page.getByTestId(`session-item-${sessionId}`);
  await expect(item).toBeVisible();
  await expect(page.getByTestId("canvas-empty")).toHaveCount(0);
  await expect(page.getByTestId("session-canvas")).toBeVisible();

  // 首条用户消息照常渲染。
  const firstMessage = page
    .locator('[data-testid="message-row"][data-role="user"]')
    .filter({ hasText: "请帮我修复登录崩溃" });
  await expect(firstMessage).toHaveCount(1);

  // 门户首轮只回正文（没有思考/工具）也要有回合收尾标题；没有过程可折，标题是静态行。
  await expect(page.getByTestId("turn-group-title")).toHaveText(/^已完成，用时 /, {
    timeout: 20_000,
  });
  await expect(page.getByTestId("turn-group")).toHaveAttribute("data-static", "true");
  await expect(page.getByTestId("turn-title-button")).toHaveCount(0);

  // 标题来自模型总结（不是首条消息截断），侧栏条目跟着换。
  await expect(item).toContainText(MODEL_REPLY, { timeout: 15_000 });
  await expect(item).not.toContainText("请帮我修复登录崩溃");

  // 标题请求不进会话消息流：日志里只有首条消息那一轮与一次模型请求。
  const history = await page.request.get(`/api/sessions/${sessionId}/history/events`, {
    headers: auth,
  });
  const body = await history.text();
  expect(countEvents(body, "turn/start")).toBe(1);
  expect(countEvents(body, "user/message")).toBe(1);
  expect(countEvents(body, "model/request")).toBe(1);

  // 收尾把会话交回空闲：测试间共享宿主，跑着的会话会占住 4 个活会话额度。
  await expect
    .poll(
      async () => {
        const response = await page.request.get(`/api/sessions/${sessionId}`, { headers: auth });
        const current = (await response.json()) as { status: string };
        return current.status;
      },
      { timeout: 20_000 },
    )
    .toBe("idle");

  // 第二条消息不再请求标题：标题只在首条消息后要一次。
  const dock = page.getByTestId("composer-input");
  await dock.fill("补充一句");
  await dock.press("Enter");
  await expect(
    page.locator('[data-testid="message-row"][data-role="user"]').filter({ hasText: "补充一句" }),
  ).toHaveCount(1);
  expect(titleRequests).toHaveLength(1);
});

test("门户新建失败在门户上可见，不静默", async ({ page }) => {
  await page.route("**/api/sessions", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 400,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "INVALID_ARGUMENT", detail: "宿主拒绝了本次新建会话" },
      }),
    });
  });
  await page.goto("/");

  const input = page.getByTestId("composer-input");
  await input.fill("试试看");
  await input.press("Enter");

  await expect(page.getByTestId("portal-error")).toContainText("宿主拒绝了本次新建会话");
  await expect(page.getByTestId("canvas-empty")).toBeVisible();
  // 失败不吞掉草稿：人可以直接重试。
  await expect(input).toHaveValue("试试看");
});

test("首条消息发送失败在输入卡上可见，不静默", async ({ page }) => {
  await page.route("**/api/sessions/*/messages", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "INTERNAL", detail: "首条消息没发出去" } }),
    });
  });
  await page.goto("/");

  const pendingCreate = createResponse(page);
  const input = page.getByTestId("composer-input");
  await input.fill("请帮我修复登录崩溃");
  await input.press("Enter");

  const sessionId = ((await (await pendingCreate).json()) as { session_id: string }).session_id;
  created.add(sessionId);

  await expect(page.getByTestId("composer-error")).toContainText("首条消息没发出去");
  // 换到 dock 后输入卡仍保留这条没发出去的输入。
  await expect(page.getByTestId("composer-input")).toHaveValue("请帮我修复登录崩溃");
});
