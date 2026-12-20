import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import type { SessionEntry } from "../src/runtime/types";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";
const STATIC_PARENT = "0123456789abcdef0123456789abcdef";
const STATIC_CHILD = "abcdef0123456789abcdef0123456789";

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

/** 发一条消息，等 mock 轮次落盘完成（status 回 idle 且 seq 已推进）。 */
async function runTurn(api: APIRequestContext, sessionId: string, content: string): Promise<void> {
  const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: { content },
  });
  expect(sent.status()).toBe(202);
  await expect
    .poll(
      async () => {
        const response = await api.get("/api/sessions", {
          headers: { Authorization: `Bearer ${WEB_TOKEN}` },
        });
        const body = (await response.json()) as { sessions: SessionEntry[] };
        const entry = body.sessions.find((item) => item.session_id === sessionId);
        if (entry === undefined) return "missing";
        return entry.status === "idle" && entry.turns >= 1 ? "ready" : `${entry.status}`;
      },
      { timeout: 30_000 },
    )
    .toBe("ready");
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

test("打开已结束会话自动恢复：无需按钮直接续聊", async ({ page, request }) => {
  const sessionId = await seed(request, `${process.cwd()}/.e2e-resume/ws-resume`);
  await runTurn(request, sessionId, "过去的问题");
  await close(request, sessionId);

  const calls: string[] = [];
  page.on("request", (sent) => {
    const url = new URL(sent.url());
    if (url.pathname.startsWith(`/api/sessions/${sessionId}/`)) {
      calls.push(`${sent.method()} ${url.pathname}${url.search}`);
    }
  });

  await open(page, sessionId);
  await expect(page.getByTestId("composer-input")).toBeEnabled({ timeout: 15_000 });
  await expect
    .poll(() => calls.filter((call) => call === `POST /api/sessions/${sessionId}/resume`).length)
    .toBe(1);
  await expect(page.getByTestId("readonly-badge")).toHaveCount(0);
  await expect(page.getByTestId("composer-ended")).toHaveCount(0);
  await expect(page.getByTestId("composer-resume")).toHaveCount(0);
  await expect(page.getByTestId("composer-send")).toBeVisible();
  await expect(page.getByTestId("composer-input")).toHaveAttribute("placeholder", /输入消息/);
  await expect(page.getByTestId("stream-end")).toHaveCount(0);
  // 历史消息经活会话基线重建，不出现只读回放终态。
  await expect(page.getByTestId("message-row")).toHaveCount(2);
  await expect(page.getByTestId("message-row").first()).toContainText("过去的问题");
  // 成功路径只走活会话两段式：不先/不再拉只读回放。
  expect(calls.some((call) => call.includes("/history/events"))).toBe(false);
  expect(calls.some((call) => call.includes("/events?snapshot=1"))).toBe(true);

  await page.getByTestId("composer-input").fill("继续任务");
  await page.getByTestId("composer-send").click();
  // 续聊发送必须真的落到新的一轮：消息行数 2 → 3，且新用户消息可见。
  await expect(page.getByTestId("message-row")).toHaveCount(3, { timeout: 15_000 });
  await expect(page.getByTestId("message-row").filter({ hasText: "继续任务" })).toBeVisible();
  expect(
    calls.filter((call) => call === `POST /api/sessions/${sessionId}/messages`),
  ).toHaveLength(1);
});

test("自动恢复失败按 code 显示文案并回退历史，输入仍可用且发送时自动续接", async ({
  page,
  request,
}) => {
  const sessionId = await seed(request, `${process.cwd()}/.e2e-resume/ws-fail`);
  await runTurn(request, sessionId, "失败前的问题");
  await close(request, sessionId);

  let fail = true;
  const resumeCalls: string[] = [];
  await page.route(`**/api/sessions/${sessionId}/resume`, async (route) => {
    resumeCalls.push(route.request().method());
    if (fail) {
      await route.fulfill({
        status: 409,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "WORKSPACE_MISSING", detail: "工作区不存在" },
        }),
      });
      return;
    }
    await route.continue();
  });

  await open(page, sessionId);
  await expect(page.getByTestId("resume-error")).toHaveText(
    "WORKSPACE_MISSING: 工作区不存在",
    { timeout: 15_000 },
  );
  await expect(page.getByTestId("resume-error")).not.toContainText("无法恢复");
  // 失败回退历史：内容仍可见，但不再显示「回放完成」终态与旧只读 UI。
  await expect(page.getByTestId("message-row").filter({ hasText: "失败前的问题" })).toBeVisible();
  await expect(page.getByTestId("stream-end")).toHaveCount(0);
  // 「已结束」不再是产品闸门：输入框与发送按钮都在，续接交给发送路径。
  await expect(page.getByTestId("composer-input")).toBeEnabled();
  await expect(page.getByTestId("composer-input")).toHaveAttribute("placeholder", /输入消息/);
  await expect(page.getByTestId("composer-send")).toBeVisible();
  await expect(page.getByTestId("readonly-badge")).toHaveCount(0);
  await expect(page.getByTestId("composer-ended")).toHaveCount(0);
  await expect(page.getByTestId("composer-resume")).toHaveCount(0);
  expect(resumeCalls).toEqual(["POST"]);

  fail = false;
  // 不点「重试」，直接输入并发送：发送路径自己续接，回答落在会话流里。
  await page.getByTestId("composer-input").fill("续接后的问题");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("message-row")).toHaveCount(3, { timeout: 30_000 });
  await expect(
    page.getByTestId("message-row").filter({ hasText: "续接后的问题" }),
  ).toBeVisible();
  await expect(page.getByTestId("resume-error")).toHaveCount(0);
  expect(resumeCalls).toEqual(["POST", "POST"]);
});

test("子代理子会话只读查看：不自动恢复，只走 history/events", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (sent) => {
    const url = new URL(sent.url());
    if (url.pathname.startsWith(`/api/sessions/${STATIC_CHILD}/`)) {
      calls.push(`${sent.method()} ${url.pathname}${url.search}`);
    }
  });
  // 静态父会话工作区不存在：固定自动恢复失败，只用来回退展示历史与子代理目录。
  await page.route(`**/api/sessions/${STATIC_PARENT}/resume`, async (route) => {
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
  // 静态父会话挂着一个已登记的静态子会话（depth=1）。
  await page.getByTestId(`session-item-${STATIC_PARENT}`).click();
  await expect(page.getByTestId("subagent-directory-toggle")).toBeVisible({ timeout: 15_000 });
  await page.getByTestId("subagent-directory-toggle").click();
  await page
    .locator(`[data-testid="subagent-entry"][data-session-id="${STATIC_CHILD}"]`)
    .click();

  await expect(page.getByTestId("message-row").filter({ hasText: "子代理回答" })).toBeVisible();
  await expect(page.getByTestId("composer-input")).toBeDisabled();
  await expect(page.getByTestId("composer-input")).toHaveAttribute(
    "placeholder",
    "子代理会话（只读查看）",
  );
  await expect(page.getByTestId("readonly-badge")).toHaveCount(0);
  await expect(page.getByTestId("composer-ended")).toHaveCount(0);
  await expect(page.getByTestId("composer-resume")).toHaveCount(0);
  expect(calls.some((call) => call.includes("/resume"))).toBe(false);
  expect(calls).toContain(`GET /api/sessions/${STATIC_CHILD}/history/events?from=0`);
  expect(calls.some((call) => call.includes(`/api/sessions/${STATIC_CHILD}/events`))).toBe(false);
});

test("自动恢复返回 SESSION_NOT_FOUND：显示找不到、画布为空且不崩溃", async ({ page, request }) => {
  const sessionId = await seed(request, `${process.cwd()}/.e2e-resume/ws-missing`);
  await runTurn(request, sessionId, "会消失的问题");
  await close(request, sessionId);

  // 模拟日志已从磁盘消失：resume 与历史回退端点都 404 SESSION_NOT_FOUND。
  const notFound = async (route: import("@playwright/test").Route) => {
    await route.fulfill({
      status: 404,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "SESSION_NOT_FOUND", detail: "会话不存在" } }),
    });
  };
  await page.route(`**/api/sessions/${sessionId}/resume`, notFound);
  await page.route(`**/api/sessions/${sessionId}/history/events*`, notFound);

  await open(page, sessionId);
  await expect(page.getByTestId("resume-error")).toHaveText("宿主里找不到这个会话", {
    timeout: 15_000,
  });
  await expect(page.getByTestId("message-row")).toHaveCount(0);
  await expect(page.getByTestId("canvas-current")).toBeVisible();
  // 找不到日志也不把 composer 锁死：错误在横幅上，输入与发送仍在。
  await expect(page.getByTestId("composer-input")).toBeEnabled();
  await expect(page.getByTestId("composer-input")).toHaveAttribute("placeholder", /输入消息/);
  await expect(page.getByTestId("composer-send")).toBeVisible();
  await expect(page.getByTestId("resume-retry")).toBeVisible();
  await expect(page.getByTestId("readonly-badge")).toHaveCount(0);
  await expect(page.getByTestId("composer-ended")).toHaveCount(0);
  await expect(page.getByTestId("composer-resume")).toHaveCount(0);
});
