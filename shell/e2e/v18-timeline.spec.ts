import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { revealAll } from "./reveal";
import { shot } from "./evidence";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
/** 证据图只在本 change 的目录里，且默认不写盘（见 e2e/evidence.ts）。 */
const OUT = "../docs/verification/session-hierarchy-dsh";
const active = new Set<string>();

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  const { mkdirSync, writeFileSync } = await import("node:fs");
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: {
      provider: "mock",
      fixture: "e2e/fixtures/two-turns.json",
      workspace,
      approval: "auto",
    },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function send(api: APIRequestContext, sessionId: string, content: string): Promise<void> {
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
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((item) => item.session_id === sessionId)?.status ?? "missing";
      },
      { timeout: 30_000 },
    )
    .toBe("idle");
}

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

/** 时间轴贴着主会话区左缘：在画布左缘之外、且不盖住消息文本。 */
async function geometry(page: Page) {
  return page.evaluate(() => {
    const rail = document.querySelector<HTMLElement>('[data-testid="session-timeline"]');
    const scroll = document.querySelector<HTMLElement>('[data-testid="canvas-scroll"]');
    const row = document.querySelector<HTMLElement>('[data-testid="message-row"]');
    const box = (node: Element | null) => {
      const rect = node?.getBoundingClientRect();
      return rect === undefined ? null : { left: rect.left, right: rect.right };
    };
    return { rail: box(rail), scroll: box(scroll), row: box(row) };
  });
}

async function dashWidth(tick: Locator): Promise<number> {
  return tick
    .locator(".timeline-dash")
    .evaluate((element) => element.getBoundingClientRect().width);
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

test("时间轴一条交互一个刻度：三档长度、hover 气泡、键盘只有焦点环", async ({
  page,
  request,
}) => {
  const sessionId = await seed(request, "ws-v18-timeline");
  await send(request, sessionId, "第一条：读一下笔记");
  await send(request, sessionId, "第二条：写一份摘要");
  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, sessionId);

  const rail = page.getByTestId("session-timeline");
  await expect(rail).toBeVisible();
  const ticks = page.getByTestId("timeline-tick");
  await expect(ticks).toHaveCount(2);

  // 刻度在画布左缘之外（不压消息），且纵向按消息顺序排。
  const geo = await geometry(page);
  if (geo.rail === null || geo.scroll === null || geo.row === null) throw new Error("缺元素");
  expect(geo.rail.left).toBeGreaterThanOrEqual(geo.scroll.left);
  expect(geo.rail.right).toBeLessThanOrEqual(geo.row.left);

  const firstTop = await ticks.nth(0).evaluate((element) => element.getBoundingClientRect().top);
  const secondTop = await ticks.nth(1).evaluate((element) => element.getBoundingClientRect().top);
  expect(secondTop).toBeGreaterThan(firstTop);
  // 常态没气泡：只有 hover 才出。
  await expect(page.getByTestId("timeline-preview")).toHaveCount(0);

  // 三档长度靠过渡切换：出货 token 必须真的给了时长，缺定义会静默变成 all 0s。
  const dashDuration = await ticks
    .nth(0)
    .locator(".timeline-dash")
    .evaluate((element) => getComputedStyle(element).transitionDuration);
  expect(dashDuration.split(", ").every((value) => value === "0.1s")).toBe(true);

  const resting = await dashWidth(ticks.nth(0));
  await ticks.nth(0).hover();
  await expect
    .poll(async () => dashWidth(ticks.nth(0)))
    .toBeGreaterThan(resting);
  const hovered = await dashWidth(ticks.nth(0));

  // 气泡：时间在顶部左对齐；下面是用户摘要（正常字重）与回答摘要（弱化）。
  const preview = page.getByTestId("timeline-preview");
  await expect(preview).toBeVisible();
  const time = page.getByTestId("timeline-time");
  await expect(time).toHaveText(/^\d{1,2} 月 \d{1,2} 日 \d{2}:\d{2}$/);
  await expect(page.getByTestId("timeline-user")).toHaveText("第一条：读一下笔记");
  await expect(page.getByTestId("timeline-answer")).toHaveText("第一答");
  const bubble = await preview.evaluate((element) => {
    const pick = (testId: string) => {
      const node = element.querySelector<HTMLElement>(`[data-testid="${testId}"]`);
      if (node === null) return null;
      const rect = node.getBoundingClientRect();
      const style = getComputedStyle(node);
      return {
        left: rect.left,
        top: rect.top,
        weight: Number(style.fontWeight),
        size: Number.parseFloat(style.fontSize),
        color: style.color,
      };
    };
    return { time: pick("timeline-time"), user: pick("timeline-user"), answer: pick("timeline-answer") };
  });
  if (bubble.time === null || bubble.user === null || bubble.answer === null) throw new Error("气泡缺段");
  // 时间在顶部、与摘要同一条左缘。
  expect(bubble.time.top).toBeLessThanOrEqual(bubble.user.top);
  expect(Math.abs(bubble.time.left - bubble.user.left)).toBeLessThanOrEqual(1);
  // 用户摘要正常字重；回答摘要更小更淡。
  expect(bubble.user.weight).toBe(400);
  expect(bubble.answer.size).toBeLessThan(bubble.user.size);
  expect(bubble.answer.color).not.toBe(bubble.user.color);
  await shot(page, OUT, "timeline-hover-1440.png");

  // 选中：比 hover 更长，且鼠标移开后不回缩；气泡不因选中而出现。
  await ticks.nth(0).click();
  await page.mouse.move(0, 0);
  await expect(ticks.nth(0)).toHaveAttribute("data-selected", "true");
  await expect(page.getByTestId("timeline-preview")).toHaveCount(0);
  await expect.poll(async () => dashWidth(ticks.nth(0))).toBeGreaterThan(hovered);
  await page.setViewportSize({ width: 720, height: 900 });
  await shot(page, OUT, "timeline-selected-720.png");

  // 键盘聚焦：只有焦点环，不弹气泡。
  let reached = false;
  for (let step = 0; step < 120 && !reached; step += 1) {
    await page.keyboard.press("Tab");
    reached = await page.evaluate(
      () => document.activeElement?.getAttribute("data-testid") === "timeline-tick",
    );
  }
  expect(reached).toBe(true);
  await expect(page.getByTestId("timeline-preview")).toHaveCount(0);
  const focused = page.locator('[data-testid="timeline-tick"]:focus');
  await expect(focused).toHaveCount(1);
  const outline = await focused.evaluate((element) => getComputedStyle(element).outlineStyle);
  expect(outline).not.toBe("none");
});

test("点击刻度把对应消息定位到画布上部", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-v18-timeline-jump");
  await send(request, sessionId, "第一条：读一下笔记");
  await send(request, sessionId, "第二条：写一份摘要");
  // 矮视口：两轮内容撑出滚动余量，才能量出「定位」。
  await page.setViewportSize({ width: 900, height: 360 });
  await open(page, sessionId);

  const scroller = page.getByTestId("canvas-scroll");
  await expect
    .poll(async () => scroller.evaluate((element) => element.scrollHeight - element.clientHeight))
    .toBeGreaterThan(40);
  const bottom = await scroller.evaluate((element) => {
    element.scrollTop = element.scrollHeight;
    return element.scrollTop;
  });
  expect(bottom).toBeGreaterThan(0);

  await page.getByTestId("timeline-tick").first().click();
  await expect(page.getByTestId("timeline-tick").first()).toHaveAttribute("data-selected", "true");
  await expect
    .poll(async () =>
      page.evaluate(() => {
        const scroll = document.querySelector<HTMLElement>('[data-testid="canvas-scroll"]');
        const row = document.querySelector<HTMLElement>(
          '[data-testid="message-row"][data-role="user"]',
        );
        if (scroll === null || row === null) return 999;
        return Math.round(
          row.getBoundingClientRect().top - scroll.getBoundingClientRect().top,
        );
      }),
    )
    .toBeLessThan(48);
  expect(await scroller.evaluate((element) => element.scrollTop)).toBeLessThan(bottom);
});
