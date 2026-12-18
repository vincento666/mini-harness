import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { ensureDir, saveJson, shotOf } from "./evidence";
import { revealAll } from "./reveal";

/**
 * 主会话区折叠行三态证据：折叠 / 展开 / hover。
 * 产出 `docs/verification/main-area-collapse-alignment/`；默认不写盘，
 * 出证据时带 `E2E_EVIDENCE=1`。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/main-area-collapse-alignment";
const LONG_URL = `https://example.com/${"a".repeat(220)}`;
const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  fixture: string,
  notes: string,
): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, notes);
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function runTurn(api: APIRequestContext, sessionId: string): Promise<void> {
  const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "开始" },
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

interface ChevronGeometry {
  width: number;
  height: number;
  strokeWidth: string;
  color: string;
  angle: number;
  left: number;
  right: number;
  centerY: number;
  titleRight: number;
  titleCenterY: number;
  rowRight: number;
}

async function chevronGeometry(scope: Locator): Promise<ChevronGeometry> {
  return scope.evaluate((element) => {
    const chevron = element.querySelector<SVGSVGElement>(".collapse-chev");
    const title = element.querySelector<HTMLElement>(
      '[data-testid$="-title"], [data-testid="turn-group-title"]',
    );
    if (chevron === null || title === null) throw new Error("chevron/title missing");
    const box = chevron.getBoundingClientRect();
    const titleBox = title.getBoundingClientRect();
    const matrix = getComputedStyle(chevron).transform;
    let angle = 0;
    if (matrix !== "none") {
      const [a, b] = matrix.replace(/^matrix\(|\)$/g, "").split(",").map(Number);
      angle = Math.round((Math.atan2(b, a) * 180) / Math.PI);
    }
    return {
      width: Math.round(box.width * 10) / 10,
      height: Math.round(box.height * 10) / 10,
      strokeWidth: chevron.getAttribute("stroke-width") ?? "",
      color: getComputedStyle(chevron).color,
      angle,
      left: box.left,
      right: box.right,
      centerY: box.top + box.height / 2,
      titleRight: titleBox.right,
      titleCenterY: titleBox.top + titleBox.height / 2,
      rowRight: element.getBoundingClientRect().right,
    };
  });
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 1440, height: 900 });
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

test("分析块：折叠只有标题，展开才露正文与计时，箭头贴标题且方向正确", async ({ page, request }) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(
    request,
    "ws-collapse-analysis",
    "e2e/fixtures/s1-stream.json",
    `${LONG_URL}\n`,
  );
  await runTurn(request, sessionId);
  await open(page, sessionId);

  const turn = page.getByTestId("turn-group").first();
  const block = page.getByTestId("turn-block").first();
  await expect(turn.getByTestId("turn-group-title")).toHaveText(/^已完成，用时 /);
  await expect(turn).toHaveAttribute("data-open", "false");
  // 折叠态：正文、思考行、统计都不在 DOM。
  await expect(page.getByTestId("turn-stats")).toHaveCount(0);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
  await shotOf(block, OUT, "01-analysis-collapsed.png");

  const turnGeometry = await chevronGeometry(turn);
  expect(turnGeometry.angle).toBe(0);
  expect(turnGeometry.width).toBe(12);
  expect(turnGeometry.height).toBe(12);
  expect(turnGeometry.strokeWidth).toBe("1.7");
  expect(turnGeometry.left - turnGeometry.titleRight).toBeGreaterThanOrEqual(4);
  expect(turnGeometry.left - turnGeometry.titleRight).toBeLessThanOrEqual(8);
  expect(turnGeometry.rowRight - turnGeometry.right).toBeGreaterThan(24);

  await turn.getByTestId("turn-title-button").click();
  await expect(turn).toHaveAttribute("data-open", "true");
  const reasoning = page.getByTestId("reasoning-row");
  await expect(reasoning).toHaveAttribute("data-expanded", "false");
  await expect(reasoning).not.toContainText("先确认用户想要流式");
  const reasoningGeometry = await chevronGeometry(reasoning);
  expect(reasoningGeometry.angle).toBe(0);
  expect(reasoningGeometry.width).toBe(turnGeometry.width);
  expect(reasoningGeometry.height).toBe(turnGeometry.height);
  expect(reasoningGeometry.strokeWidth).toBe(turnGeometry.strokeWidth);
  expect(reasoningGeometry.color).toBe(turnGeometry.color);
  expect(reasoningGeometry.left - reasoningGeometry.titleRight).toBeGreaterThanOrEqual(4);
  expect(reasoningGeometry.left - reasoningGeometry.titleRight).toBeLessThanOrEqual(8);
  await shotOf(block, OUT, "01-analysis-expanded-turn.png");

  const reasoningRow = reasoning;
  const restColor = await reasoningRow
    .getByTestId("reasoning-row-title")
    .evaluate((element) => getComputedStyle(element).color);
  await reasoningRow.locator("button[aria-expanded]").hover();
  // 颜色有 100ms 过渡：等它落定再读值。
  await expect
    .poll(
      async () =>
        reasoningRow
          .getByTestId("reasoning-row-title")
          .evaluate((element) => getComputedStyle(element).color),
      { timeout: 2_000 },
    )
    .not.toBe(restColor);
  const hover = await reasoningRow.evaluate((element) => {
    const title = element.querySelector<HTMLElement>('[data-testid="reasoning-row-title"]');
    const chevron = element.querySelector<SVGSVGElement>(".collapse-chev");
    const surface = element.querySelector<HTMLElement>('[data-testid="reasoning-row-surface"]');
    return {
      titleColor: title === null ? "" : getComputedStyle(title).color,
      chevronColor: chevron === null ? "" : getComputedStyle(chevron).color,
      background: surface === null ? "" : getComputedStyle(surface).backgroundColor,
      underline: title === null ? "" : getComputedStyle(title).textDecorationLine,
    };
  });
  expect(hover.titleColor).not.toBe(restColor);
  expect(hover.chevronColor).toBe(hover.titleColor);
  expect(hover.background).toBe("rgba(0, 0, 0, 0)");
  expect(hover.underline).toBe("none");
  await shotOf(block, OUT, "01-analysis-hover.png");

  await reasoningRow.locator("button[aria-expanded]").click();
  await expect(reasoningRow).toHaveAttribute("data-expanded", "true");
  expect((await chevronGeometry(reasoningRow)).angle).toBe(90);
  await expect(reasoningRow).toHaveText(/先确认用户想要流式/);
  const body = await reasoningRow.evaluate((element) => {
    const node = element.querySelector<HTMLElement>('[role="region"]');
    if (node === null) throw new Error("body missing");
    return {
      scrollWidth: node.scrollWidth,
      clientWidth: node.clientWidth,
      overflowWrap: getComputedStyle(node).overflowWrap,
    };
  });
  expect(body.scrollWidth).toBeLessThanOrEqual(body.clientWidth + 1);
  expect(body.overflowWrap).toBe("anywhere");
  await shotOf(block, OUT, "01-analysis-expanded-row.png");

  saveJson(OUT, "geometry-analysis.json", {
    turn: turnGeometry,
    reasoning: reasoningGeometry,
    hover,
    body,
  });
});

test("完成块：折叠态没有计数与过程行，展开后计数同一行且长串不横向溢出", async ({ page, request }) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(
    request,
    "ws-collapse-done",
    "e2e/fixtures/v1-visual.json",
    `${LONG_URL}\n`,
  );
  await runTurn(request, sessionId);
  await open(page, sessionId);

  const turn = page.getByTestId("turn-group").last();
  const block = page.getByTestId("turn-block").last();
  await expect(turn).toHaveAttribute("data-running", "false");
  await expect(turn).toHaveAttribute("data-open", "false");
  await expect(turn.getByTestId("turn-group-title")).toHaveText(/^已完成，用时 /);
  await expect(turn.getByTestId("turn-stats")).toHaveCount(0);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await shotOf(block, OUT, "02-done-collapsed.png");

  const collapsedGeometry = await chevronGeometry(turn);
  expect(collapsedGeometry.angle).toBe(0);
  expect(collapsedGeometry.width).toBe(12);
  expect(collapsedGeometry.height).toBe(12);
  expect(collapsedGeometry.strokeWidth).toBe("1.7");
  // 完成态与「已深度思考」的箭头完全同款。
  const turnColor = collapsedGeometry.color;

  await turn.getByTestId("turn-title-button").click();
  await expect(turn).toHaveAttribute("data-open", "true");
  const stats = page.getByTestId("turn-stats");
  await expect(stats).toBeVisible();
  await expect(stats).toContainText("步");
  await expect(stats).toContainText("次工具调用");
  await expect(stats).toContainText("个文件");

  const statsLayout = await stats.evaluate((element) => {
    const children = Array.from(element.children) as HTMLElement[];
    const tops = children.map((child) => child.getBoundingClientRect().top);
    return {
      lines: new Set(tops.map((top) => Math.round(top))).size,
      whiteSpace: getComputedStyle(element).whiteSpace,
      wrap: getComputedStyle(element).flexWrap,
      scrollWidth: element.scrollWidth,
      clientWidth: element.clientWidth,
    };
  });
  expect(statsLayout.lines).toBe(1);
  expect(statsLayout.whiteSpace).toBe("nowrap");
  expect(statsLayout.wrap).toBe("nowrap");
  expect(statsLayout.scrollWidth).toBeLessThanOrEqual(statsLayout.clientWidth + 1);

  const reasoning = page.getByTestId("reasoning-row");
  expect((await chevronGeometry(reasoning)).angle).toBe(0);
  expect((await chevronGeometry(reasoning)).color).toBe(turnColor);
  await shotOf(block, OUT, "02-done-expanded.png");

  await reasoning.locator("button[aria-expanded]").hover();
  await shotOf(block, OUT, "02-done-hover.png");

  // 轮标题本身：hover 时文字与箭头一起变亮，背景与下划线不变。
  const turnRest = await turn
    .getByTestId("turn-group-title")
    .evaluate((element) => getComputedStyle(element).color);
  await turn.getByTestId("turn-title-button").hover();
  await expect
    .poll(
      async () =>
        turn
          .getByTestId("turn-group-title")
          .evaluate((element) => getComputedStyle(element).color),
      { timeout: 2_000 },
    )
    .not.toBe(turnRest);
  const turnHover = await turn.evaluate((element) => {
    const title = element.querySelector<HTMLElement>('[data-testid="turn-group-title"]');
    const chevron = element.querySelector<SVGSVGElement>(".turn-chev");
    return {
      titleColor: title === null ? "" : getComputedStyle(title).color,
      chevronColor: chevron === null ? "" : getComputedStyle(chevron).color,
      background: getComputedStyle(element).backgroundColor,
      underline: title === null ? "" : getComputedStyle(title).textDecorationLine,
    };
  });
  expect(turnHover.chevronColor).toBe(turnHover.titleColor);
  expect(turnHover.background).toBe("rgba(0, 0, 0, 0)");
  expect(turnHover.underline).toBe("none");
  await shotOf(block, OUT, "02-done-title-hover.png");

  const tool = page.getByTestId("tool-row").last();
  await tool.locator("button[aria-expanded]").click();
  await expect(tool).toHaveAttribute("data-expanded", "true");
  await expect(tool).toContainText("结果");
  const result = await tool.evaluate((element) => {
    const pres = element.querySelectorAll<HTMLElement>("pre");
    const pre = pres[pres.length - 1];
    if (pre === undefined) throw new Error("result pre missing");
    return {
      scrollWidth: pre.scrollWidth,
      clientWidth: pre.clientWidth,
      overflowWrap: getComputedStyle(pre).overflowWrap,
      whiteSpace: getComputedStyle(pre).whiteSpace,
    };
  });
  expect(result.scrollWidth).toBeLessThanOrEqual(result.clientWidth + 1);
  expect(result.overflowWrap).toBe("anywhere");
  expect(result.whiteSpace).toBe("pre-wrap");

  saveJson(OUT, "geometry.json", {
    turn: collapsedGeometry,
    reasoning: await chevronGeometry(reasoning),
    stats: statsLayout,
    result,
    turnHover,
  });
});
