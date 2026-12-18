import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";

/** I-1 的真流式验证：用验收侧自造的慢端点（首片迟到 6s），观察真实的「请求已发、首块未到、无 usage」状态。 */
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const STUB = "http://127.0.0.1:19531/v1";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

async function open(page: Page, id: string): Promise<void> {
  await page.goto("/");
  await expect(page.locator('[data-testid^="session-item-"]').first()).toBeVisible();
  await page.getByTestId(`session-item-${id}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

test("真实流式态：首块未到且无 usage 时 TTFT 组显示「…」且 data-state=running", async ({
  page,
  request,
}) => {
  const workspace = "/tmp/verify/synth/ws-live";
  mkdirSync(workspace, { recursive: true });
  const created = await request.post("/api/sessions", {
    headers: HEADERS,
    data: {
      provider: "openai",
      model: "stub-model",
      base_url: STUB,
      api_key_env: "MINIHNS_E2E_KEY",
      approval: "auto",
      workspace,
    },
  });
  if (created.status() !== 201) {
    console.log("LIVE_CREATE_FAILED " + created.status() + " " + (await created.text()));
  }
  expect(created.status()).toBe(201);
  const { session_id: sessionId } = (await created.json()) as { session_id: string };
  console.log("LIVE_SESSION " + sessionId);

  await open(page, sessionId);
  const sent = await request.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "慢一点回" },
  });
  expect(sent.status()).toBe(202);

  // 6 秒的「首块未到」窗口里抓样本
  type Snap = { ttft: number; text: string; state: string; empty: string };
  const snap = (): Promise<Snap> =>
    page.evaluate(() => {
      const node = document.querySelector<HTMLElement>('[data-testid="usage-ttft"]');
      const empty = document.querySelector<HTMLElement>('[data-testid="usage-empty"]');
      return {
        ttft: document.querySelectorAll('[data-testid="usage-ttft"]').length,
        text: node?.textContent ?? "",
        state: node?.getAttribute("data-state") ?? "",
        empty: empty?.textContent ?? "",
      };
    });

  let hit = false;
  let observed: Snap | null = null;
  for (let attempt = 0; attempt < 50; attempt += 1) {
    const current = await snap();
    if (current.ttft === 1 && current.text === "…" && current.state === "running") {
      hit = true;
      observed = current;
      break;
    }
    await page.waitForTimeout(100);
  }
  console.log("LIVE_DURING " + JSON.stringify(observed));
  expect(hit).toBe(true);
  expect(observed!.empty).toBe("—");

  // 流完之后要收敛成真数字
  await expect(page.getByTestId("usage-ttft")).toHaveAttribute("data-state", "settled", {
    timeout: 30_000,
  });
  const settled = await page.getByTestId("usage-ttft").innerText();
  console.log("LIVE_SETTLED " + JSON.stringify(settled));
  expect(settled).toMatch(/^TTFT 均值 (\d+ ms|\d+\.\d s)$/);

  await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS });
});
