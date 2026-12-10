import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };

const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  fixture = FIXTURE,
): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace: `${process.cwd()}/.e2e/${name}` },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function close(api: APIRequestContext, sessionId: string): Promise<void> {
  await api.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
  active.delete(sessionId);
}

async function lastSeqOf(api: APIRequestContext, sessionId: string): Promise<number> {
  const response = await api.get("/api/sessions", { headers: HEADERS });
  const body = (await response.json()) as {
    sessions: Array<{ session_id: string; last_seq: number }>;
  };
  const entry = body.sessions.find((item) => item.session_id === sessionId);
  expect(entry).toBeDefined();
  return entry?.last_seq ?? -1;
}

/** 发一条消息，等 mock 轮次落盘完成（status 回 idle 且 seq 已推进）。 */
async function runTurn(
  api: APIRequestContext,
  sessionId: string,
  content = "你好",
  minSeq = 4,
): Promise<void> {
  const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content },
  });
  expect(sent.status()).toBe(202);
  await expect
    .poll(
      async () => {
        const response = await api.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string; last_seq: number }>;
        };
        const entry = body.sessions.find((item) => item.session_id === sessionId);
        if (entry === undefined) return "missing";
        return entry.status === "idle" && entry.last_seq >= minSeq
          ? "ready"
          : `${entry.status}:${entry.last_seq}`;
      },
      { timeout: 30_000 },
    )
    .toBe("ready");
}

function watchLiveRequests(page: Page, sessionId: string) {
  const requests: Array<{ url: string; lastEventId: string | null }> = [];
  page.on("request", (sent) => {
    const url = new URL(sent.url());
    if (
      url.pathname === `/api/sessions/${sessionId}/events` &&
      url.searchParams.get("snapshot") !== "1"
    ) {
      requests.push({
        url: sent.url(),
        lastEventId: sent.headers()["last-event-id"] ?? null,
      });
    }
  });
  return requests;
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

test("活会话两段式：snapshot 基线被无游标全量回放替换且刷新不重复", async ({
  page,
  request,
}) => {
  const sessionId = await seed(request, "ws-two-phase");
  await runTurn(request, sessionId);

  const liveRequests = watchLiveRequests(page, sessionId);

  // 让直播回放慢一拍，观察「先 snapshot 基线、后回放替换」的切换。
  await page.route(new RegExp(`/api/sessions/${sessionId}/events(\\?|$)`), async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get("snapshot") === "1") return route.continue();
    await new Promise((resolve) => setTimeout(resolve, 700));
    return route.continue();
  });

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await expect(page.getByTestId("canvas-baseline")).toBeVisible();
  await expect(page.getByTestId("baseline-message")).toHaveCount(2);

  await expect(page.getByTestId("canvas-baseline")).toHaveCount(0);
  await expect(page.getByTestId("message-row")).toHaveCount(2);
  await expect(page.getByTestId("message-row").first()).toHaveAttribute("data-role", "user");
  await expect(page.getByTestId("message-row").nth(1)).toContainText("mock 回答");
  await expect(page.getByTestId("turn-row")).toHaveCount(1);

  // 直播连接无游标、首连不带 Last-Event-ID。
  expect(liveRequests).toHaveLength(1);
  expect(new URL(liveRequests[0].url).searchParams.has("from")).toBe(false);
  expect(liveRequests[0].lastEventId).toBeNull();

  const rowKeys = () =>
    page
      .locator('[data-testid="message-row"], [data-testid="turn-row"]')
      .evaluateAll((nodes) =>
        nodes.map(
          (node) => `${node.getAttribute("data-testid")}:${node.getAttribute("data-seq")}`,
        ),
      );
  const before = await rowKeys();
  expect(before.length).toBe(3);

  await page.reload();
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-baseline")).toHaveCount(0);
  await expect(page.getByTestId("message-row")).toHaveCount(2);
  await expect.poll(rowKeys).toEqual(before);
});

test("断线恢复：带 Last-Event-ID 从游标续读，消息不重不漏", async ({
  page,
  context,
  request,
}) => {
  const sessionId = await seed(request, "ws-reconnect", "e2e/fixtures/two-turns.json");
  await runTurn(request, sessionId, "第一问");
  const liveRequests = watchLiveRequests(page, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("message-row")).toHaveCount(2);
  await expect(page.getByTestId("message-row").nth(1)).toContainText("第一答");
  // 回放是同一批帧，稍等游标走完 turn/end 再记基线。
  await page.waitForTimeout(200);
  const cursor = await lastSeqOf(request, sessionId);
  expect(liveRequests).toHaveLength(1);

  await context.setOffline(true);
  // `setOffline` 只挡新连接；活跃的 SSE 流要用 window.stop 主动掐断才看得到断线。
  await page.evaluate(() => window.stop());
  await expect(page.getByTestId("connection-reconnecting")).toBeVisible();

  // 浏览器离线时，宿主仍在落盘：这一段只能在恢复后由 Last-Event-ID 补上。
  await runTurn(request, sessionId, "第二问", cursor + 1);
  await context.setOffline(false);

  await expect(page.getByTestId("connection-reconnecting")).toHaveCount(0, {
    timeout: 15_000,
  });
  await expect(page.getByTestId("message-row")).toHaveCount(4);
  await expect(page.getByTestId("message-row").nth(1)).toContainText("第一答");
  await expect(page.getByTestId("message-row").nth(3)).toContainText("第二答");

  expect(liveRequests.length).toBeGreaterThanOrEqual(2);
  const reconnects = liveRequests.slice(1);
  for (const reconnect of reconnects) {
    expect(new URL(reconnect.url).searchParams.has("from")).toBe(false);
    expect(reconnect.lastEventId).toBe(String(cursor));
  }
});

test("已结束会话只读回放：history/events 一次，不碰活流", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-readonly", "e2e/fixtures/two-turns.json");
  await runTurn(request, sessionId, "过去的问题");
  await close(request, sessionId);

  const paths: string[] = [];
  page.on("request", (sent) => {
    const url = new URL(sent.url());
    if (url.pathname.startsWith(`/api/sessions/${sessionId}/`)) {
      paths.push(`${url.pathname}${url.search}`);
    }
  });

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await expect(page.getByTestId("message-row")).toHaveCount(2);
  await expect(page.getByTestId("message-row").first()).toContainText("过去的问题");
  await expect(page.getByTestId("message-row").nth(1)).toContainText("第一答");
  await expect(page.getByTestId("turn-row")).toHaveCount(1);
  await expect(page.getByTestId("stream-end")).toHaveAttribute(
    "data-reason",
    "history_complete",
  );
  await expect(page.getByTestId("composer-ended")).toContainText("会话已结束（只读）");
  await expect(page.getByTestId("composer-input")).toBeDisabled();

  expect(paths).toContain(`/api/sessions/${sessionId}/history/events?from=0`);
  expect(paths.some((path) => path.includes("/events") && !path.includes("/history/"))).toBe(
    false,
  );
  expect(paths.some((path) => path.includes("/resume") || path.includes("/messages"))).toBe(
    false,
  );
});

test("session_ended 后显示终态且不再重连", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-ended-stream");
  const liveRequests = watchLiveRequests(page, sessionId);

  await page.goto("/");
  const opened = page.waitForRequest((sent) => {
    const url = new URL(sent.url());
    return (
      url.pathname === `/api/sessions/${sessionId}/events` &&
      url.searchParams.get("snapshot") !== "1"
    );
  });
  await page.getByTestId(`session-item-${sessionId}`).click();
  await opened;

  await close(request, sessionId);
  await expect(page.getByTestId("stream-end")).toContainText("会话已结束");
  expect(liveRequests).toHaveLength(1);

  await page.waitForTimeout(3000);
  expect(liveRequests).toHaveLength(1);
});
