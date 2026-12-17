import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/interaction-summary-collapse";
const active = new Set<string>();

async function seed(api: APIRequestContext, name: string, fixture: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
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
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

interface Geometry {
  height: number;
  paddingLeft: number;
  paddingRight: number;
  titleSize: string;
  titleLine: string;
  metricsSize: string;
  chevronRight: number;
  headRight: number;
  bubbleBottom: number;
  actionsTop: number;
  actionsLeft: number;
  bubbleLeft: number;
}

/** 收起的交互总标题 + 用户气泡下方动作：几何与字阶按 dsh 的行语言实测。 */
test("交互总标题与用户气泡动作按 dsh 对齐", async ({ page, request }) => {
  test.setTimeout(120_000);
  mkdirSync(OUT, { recursive: true });
  const sessionId = await seed(request, "ws-v10-align", "e2e/fixtures/v5-interaction.json");
  await request.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "帮我读笔记并写一份摘要" },
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, sessionId);

  const group = page.getByTestId("interaction-group").last();
  await expect(group).toHaveAttribute("data-state", "done");
  const head = group.locator(".interaction-head");
  // 收起态（500ms grace 之后自动收起）：标题按钮 aria-expanded=false，整行仍是可点区域。
  await expect(group.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "false",
    { timeout: 20_000 },
  );

  const geometry = (await head.evaluate((element): Geometry => {
    const headBox = element.getBoundingClientRect();
    const title = element.querySelector('[data-testid="interaction-title"]');
    const metrics = element.querySelector('[data-testid="interaction-metrics"]');
    const chevron = element.querySelector(".turn-chev");
    const bubble = document.querySelector('[data-testid="message-row"][data-role="user"] .bubble');
    const actions = document.querySelector('[data-testid="message-actions"]');
    const headStyle = getComputedStyle(element);
    const titleStyle = title === null ? null : getComputedStyle(title);
    const metricsStyle = metrics === null ? null : getComputedStyle(metrics);
    return {
      height: Math.round(headBox.height),
      paddingLeft: Math.round(Number.parseFloat(headStyle.paddingLeft)),
      paddingRight: Math.round(Number.parseFloat(headStyle.paddingRight)),
      titleSize: titleStyle?.fontSize ?? "",
      titleLine: titleStyle?.lineHeight ?? "",
      metricsSize: metricsStyle?.fontSize ?? "",
      chevronRight: chevron === null ? -1 : Math.round(chevron.getBoundingClientRect().right),
      headRight: Math.round(headBox.right),
      bubbleBottom: bubble === null ? -1 : Math.round(bubble.getBoundingClientRect().bottom),
      actionsTop: actions === null ? -1 : Math.round(actions.getBoundingClientRect().top),
      actionsLeft: actions === null ? -1 : Math.round(actions.getBoundingClientRect().left),
      bubbleLeft: bubble === null ? -1 : Math.round(bubble.getBoundingClientRect().left),
    };
  })) as Geometry;
  writeFileSync(`${OUT}/align-geometry.json`, `${JSON.stringify(geometry, null, 2)}\n`);

  // 行高 32、左右内边距 8：整行是一个可点的矩形，不是裸文字。
  expect(geometry.height).toBeGreaterThanOrEqual(32);
  expect(geometry.paddingLeft).toBe(8);
  expect(geometry.paddingRight).toBe(8);
  // 标题 13/20、指标 12/16。
  expect(geometry.titleSize).toBe("13px");
  expect(geometry.titleLine).toBe("20px");
  expect(geometry.metricsSize).toBe("12px");
  // 展开箭头贴在行的右端。
  expect(geometry.headRight - geometry.chevronRight).toBeLessThanOrEqual(12);
  // 用户气泡的动作在气泡下方，不贴右侧、不漂在行中间。
  expect(geometry.actionsTop).toBeGreaterThanOrEqual(geometry.bubbleBottom);
  expect(geometry.actionsTop - geometry.bubbleBottom).toBeLessThanOrEqual(8);

  for (const width of [1440, 1024, 720]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({ path: `${OUT}/align-${width}.png`, fullPage: false });
  }
});
