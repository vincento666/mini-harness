import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };

const active = new Set<string>();

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture: FIXTURE, workspace: `${process.cwd()}/.e2e/${name}` },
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

/** 发一条消息，等 mock 轮次落盘完成（status 回 idle 且 seq 已推进）。 */
async function runTurn(api: APIRequestContext, sessionId: string): Promise<void> {
  const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "你好" },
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
        return entry.status === "idle" && entry.last_seq >= 4
          ? "ready"
          : `${entry.status}:${entry.last_seq}`;
      },
      { timeout: 30_000 },
    )
    .toBe("ready");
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

  const liveRequests: Array<{ url: string; lastEventId: string | null }> = [];
  page.on("request", (sent) => {
    const url = new URL(sent.url());
    if (url.pathname === `/api/sessions/${sessionId}/events` && url.searchParams.get("snapshot") !== "1") {
      liveRequests.push({ url: sent.url(), lastEventId: sent.headers()["last-event-id"] ?? null });
    }
  });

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
