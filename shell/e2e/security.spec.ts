import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };

const active = new Set<string>();

async function seed(api: APIRequestContext, name: string, fixture: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace: `${process.cwd()}/.e2e/${name}` },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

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
  for (const sessionId of [...active]) {
    await request
      .delete(`/api/sessions/${sessionId}`, { headers: HEADERS })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});

test("话术 payload 按纯文本渲染，不注入 DOM", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-xss", "e2e/fixtures/xss.json");
  await runTurn(request, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  const reply = page.getByTestId("message-row").nth(1);
  await expect(reply).toContainText('<img src=x onerror="window.__pwned=1">');
  await expect(page.locator("img")).toHaveCount(0);
  expect(
    await page.evaluate(() => (window as unknown as { __pwned?: number }).__pwned),
  ).toBeUndefined();
});

test("控制面托管壳构建产物，/api 同源", async ({ request }) => {
  const index = await request.get("/");
  expect(index.status()).toBe(200);
  expect(await index.text()).toContain('id="root"');

  const health = await request.get("/api/health", { headers: HEADERS });
  expect(health.status()).toBe(200);
  expect(((await health.json()) as { protocol: number }).protocol).toBe(1);
});
