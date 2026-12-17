import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/shell-ui-polish-2";

async function seed(api: APIRequestContext): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/ws-v1-visual`;
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: {
      provider: "mock",
      fixture: "e2e/fixtures/v1-visual.json",
      workspace,
      approval: "auto",
    },
  });
  expect(response.status()).toBe(201);
  return ((await response.json()) as { session_id: string }).session_id;
}

test("标题与 tab：dsh 布局 + mini 胶囊（两档截图）", async ({ page, request }) => {
  const sessionId = await seed(request);
  const sent = await request.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "开始" },
  });
  expect(sent.status()).toBe(202);
  await expect
    .poll(
      async () => {
        const response = await request.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((item) => item.session_id === sessionId)?.status ?? "missing";
      },
      { timeout: 30_000 },
    )
    .toBe("idle");

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
  await page.mouse.move(0, 0);
  const metrics = await page.evaluate(() => {
    const pick = (selector: string) => {
      const el = document.querySelector(selector) as HTMLElement;
      const style = getComputedStyle(el);
      const box = el.getBoundingClientRect();
      return {
        fontSize: style.fontSize,
        lineHeight: style.lineHeight,
        fontWeight: style.fontWeight,
        color: style.color,
        height: Math.round(box.height),
        top: Math.round(box.top),
        left: Math.round(box.left),
      };
    };
    const tabs = document.querySelector(".canvas-tabs") as HTMLElement;
    const tabsStyle = getComputedStyle(tabs);
    return {
      title: pick('[data-testid="canvas-current"]'),
      workspace: pick('[data-testid="session-header-workspace"]'),
      tabs: {
        height: Math.round(tabs.getBoundingClientRect().height),
        gap: tabsStyle.gap,
        left: Math.round(tabs.getBoundingClientRect().left),
        top: Math.round(tabs.getBoundingClientRect().top),
      },
      conversation: pick('[data-testid="view-conversation"]'),
      events: pick('[data-testid="view-events"]'),
      trajectory: pick('[data-testid="view-trajectory"]'),
    };
  });
  console.log(`HEADER ${JSON.stringify(metrics)}`);
  await page.screenshot({ path: `${OUT}/30-header-1440.png` });
  await page.setViewportSize({ width: 720, height: 900 });
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/30-header-720.png` });
  await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS });
});
