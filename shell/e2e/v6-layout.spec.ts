import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { revealAll } from "./reveal";
import { ensureDir, shot } from "./evidence";

/**
 * UAT-A1 / A10 / A11：整页不滚、标题栏、三栏拖拽。
 *
 * 判据钉「值」：文档 scrollHeight 不得超过视口、composer 底边不得出视口、
 * 拖拽后的栏宽与 localStorage 里的一致；截图落 `docs/verification/interaction-summary-collapse/`。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/interaction-summary-collapse";
const LAYOUT_KEY = "shell:layout:1";
const active = new Set<string>();

async function seed(api: APIRequestContext): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/ws-layout`;
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture: "e2e/fixtures/v1-visual.json", workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function runTurn(api: APIRequestContext, sessionId: string): Promise<void> {
  // 6 轮：交互结束后总标题会自动收起，4 轮的内容刚好落在一屏内，测不出「画布内滚」。
  for (let index = 0; index < 6; index += 1) {
    const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
      headers: HEADERS,
      data: { content: `开始 ${index + 1}` },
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
}

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

/** 整页几何：文档不许比视口高/宽；内部滚动容器必须真的能滚。 */
async function metrics(page: Page) {
  return page.evaluate(() => {
    const canvas = document.querySelector('[data-testid="canvas-scroll"]');
    return {
      docHeight: document.documentElement.scrollHeight,
      bodyHeight: document.body.scrollHeight,
      docWidth: document.documentElement.scrollWidth,
      viewportHeight: window.innerHeight,
      viewportWidth: window.innerWidth,
      canvasScrollHeight: canvas === null ? 0 : canvas.scrollHeight,
      canvasClientHeight: canvas === null ? 0 : canvas.clientHeight,
    };
  });
}

async function expectNoPageScroll(page: Page): Promise<void> {
  const value = await metrics(page);
  expect(value.docHeight).toBeLessThanOrEqual(value.viewportHeight);
  expect(value.bodyHeight).toBeLessThanOrEqual(value.viewportHeight);
  expect(value.docWidth).toBeLessThanOrEqual(value.viewportWidth);
  // 会话内容比画布高：滚动发生在主会话区内部，而不是整页。
  expect(value.canvasScrollHeight).toBeGreaterThan(value.canvasClientHeight);
}

async function expectComposerInViewport(page: Page): Promise<void> {
  const box = await page.getByTestId("composer-card").boundingBox();
  const viewport = page.viewportSize();
  expect(box).not.toBeNull();
  expect(viewport).not.toBeNull();
  expect(box!.y + box!.height).toBeLessThanOrEqual(viewport!.height + 0.5);
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
  await page.setViewportSize({ width: 1440, height: 900 });
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("整页不滚：只有主会话区内部滚，三档窗口都成立", async ({ page, request }) => {
  ensureDir(OUT);
  const sessionId = await seed(request);
  await runTurn(request, sessionId);
  await open(page, sessionId);

  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 720, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoPageScroll(page);
    await expectComposerInViewport(page);
    await shot(page, OUT, `06-layout-${viewport.width}.png`);
  }

  // 小窗口按 dsh 自适应：<720 左栏收起成覆盖层，顶栏留开关；主区与 composer 不变。
  await page.setViewportSize({ width: 720, height: 900 });
  await expect(page.getByTestId("session-sidebar")).toBeHidden();
  await expect(page.getByTestId("sidebar-toggle")).toBeVisible();
  await expect(page.getByTestId("composer-card")).toBeVisible();
  await expectNoPageScroll(page);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByTestId("right-rail-toggle").click();
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");
  await expectNoPageScroll(page);
  await expectComposerInViewport(page);
});

test("标题栏：标题与三页签左对齐置顶，右栏开关同属标题栏", async ({ page, request }) => {
  const sessionId = await seed(request);
  await runTurn(request, sessionId);
  await open(page, sessionId);

  const topbar = page.getByTestId("session-topbar");
  await expect(topbar).toBeVisible();
  const title = page.getByTestId("canvas-current");
  const tabs = page.getByTestId("view-conversation");
  const railToggle = page.getByTestId("right-rail-toggle");

  // 三者在同一标题栏里；标题与页签同一条左竖线。
  for (const element of [title, tabs, railToggle]) {
    await expect(element).toBeVisible();
    expect(await topbar.evaluate((bar, node) => bar.contains(node), await element.elementHandle())).toBe(true);
  }
  // 判据钉文字左缘（不是盒子）：标题按 DSH `.crumb{padding:4px 8px}`、首个页签按
  // `.tabs` 的 +8 与 `.tab` 的 -10/+10，两处文字必须落在同一条竖线上；只比盒子会漏掉内距差。
  const textLeft = async (locator: Locator): Promise<number> =>
    locator.evaluate((node) => {
      const range = document.createRange();
      range.selectNodeContents(node);
      return range.getBoundingClientRect().left;
    });
  expect(Math.abs((await textLeft(title)) - (await textLeft(tabs)))).toBeLessThanOrEqual(1);

  const titleBox = (await title.boundingBox())!;
  const tabsBox = (await tabs.boundingBox())!;
  expect(tabsBox.y).toBeGreaterThan(titleBox.y);

  // 右栏开关与标题同一竖直高度（与折叠/展开无关）。
  const toggleBox = (await railToggle.boundingBox())!;
  const titleMid = titleBox.y + titleBox.height / 2;
  const toggleMid = toggleBox.y + toggleBox.height / 2;
  expect(Math.abs(titleMid - toggleMid)).toBeLessThanOrEqual(2);

  // 标题栏底边有发丝线，正文在它下面滚。
  const border = await topbar.evaluate((element) => getComputedStyle(element).borderBottomWidth);
  expect(Number.parseFloat(border)).toBeGreaterThan(0);

  await page.getByTestId("right-rail-toggle").click();
  const openBox = (await railToggle.boundingBox())!;
  expect(Math.abs(openBox.y - toggleBox.y)).toBeLessThanOrEqual(1);
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");
});

test("三栏可拖拽调宽并持久化", async ({ page, request }) => {
  const sessionId = await seed(request);
  await runTurn(request, sessionId);
  await open(page, sessionId);

  const sidebar = page.getByTestId("session-sidebar");
  const before = (await sidebar.boundingBox())!.width;

  const handle = page.getByTestId("sidebar-resizer");
  const box = (await handle.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + 120);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 80, box.y + 120, { steps: 6 });
  await page.mouse.up();

  const after = (await sidebar.boundingBox())!.width;
  expect(after).toBeGreaterThan(before + 40);
  const saved = await page.evaluate((key) => localStorage.getItem(key), LAYOUT_KEY);
  expect(JSON.parse(saved ?? "{}").sidebar).toBe(Math.round(after));

  // 刷新后仍是拖过的宽度。
  await open(page, sessionId);
  expect((await sidebar.boundingBox())!.width).toBeCloseTo(after, 0);

  // 右栏：打开后拖左变宽，同样落盘。
  await page.getByTestId("right-rail-toggle").click();
  const rail = page.getByTestId("right-rail");
  const railBefore = (await rail.boundingBox())!.width;
  const railHandle = page.getByTestId("rail-resizer");
  const railBox = (await railHandle.boundingBox())!;
  await page.mouse.move(railBox.x + railBox.width / 2, railBox.y + 120);
  await page.mouse.down();
  await page.mouse.move(railBox.x + railBox.width / 2 - 70, railBox.y + 120, { steps: 6 });
  await page.mouse.up();
  const railAfter = (await rail.boundingBox())!.width;
  expect(railAfter).toBeGreaterThan(railBefore + 40);
  const savedRail = await page.evaluate((key) => localStorage.getItem(key), LAYOUT_KEY);
  expect(JSON.parse(savedRail ?? "{}").rail).toBe(Math.round(railAfter));

  // 夹取：拖动越界也不越过 dsh 口径的上限。
  const extreme = (await railHandle.boundingBox())!;
  await page.mouse.move(extreme.x + extreme.width / 2, extreme.y + 120);
  await page.mouse.down();
  await page.mouse.move(extreme.x - 2000, extreme.y + 120, { steps: 4 });
  await page.mouse.up();
  const clamped = (await rail.boundingBox())!.width;
  expect(clamped).toBeLessThanOrEqual(560);
  await expectNoPageScroll(page);
});
