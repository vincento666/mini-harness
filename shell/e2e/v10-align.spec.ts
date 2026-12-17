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
  titleText: string;
  titleColor: string;
  titleWeight: string;
  titleSize: string;
  titleLine: string;
  height: number;
  paddingLeft: number;
  paddingRight: number;
  markDisplay: string;
  metricsDisplay: string;
  metricsText: string;
  titleRight: number;
  metricsLeft: number;
  metricsRight: number;
  chevronLeft: number;
  chevronRight: number;
  chevronColor: string;
  chevronTransform: string;
  headRight: number;
  headBackground: string;
  headHoverBackground: string;
  bubbleBottom: number;
  bubbleRight: number;
  actionsTop: number;
  actionsRight: number;
  actionsChildren: string[];
  timeText: string;
  timeSize: string;
  timeColor: string;
  timeRight: number;
  copyLeft: number;
  copyRight: number;
}

/**
 * dsh 参考图（ref-0e211ed3）复核：收起态总标题是一行内联文字 + 箭头；气泡下方先时间后复制。
 * 0.1.5 UAT 追加：收起态同一行补工具/文件两项统计与本轮速率（箭头仍在最右）。
 */
test("交互总标题收起态与用户气泡动作按参考图对齐", async ({ page, request }) => {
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

  const read = (): Promise<Geometry> =>
    head.evaluate((element): Geometry => {
      const headBox = element.getBoundingClientRect();
      const title = element.querySelector<HTMLElement>('[data-testid="interaction-title"]');
      const mark = element.querySelector<HTMLElement>('[data-testid="interaction-mark"]');
      const metrics = element.querySelector<HTMLElement>('[data-testid="interaction-metrics"]');
      const chevron = element.querySelector<HTMLElement>(".turn-chev");
      const bubble = document.querySelector<HTMLElement>(
        '[data-testid="message-row"][data-role="user"] .bubble',
      );
      const actions = document.querySelector<HTMLElement>('[data-testid="message-actions"]');
      const time = document.querySelector<HTMLElement>('[data-testid="message-time"]');
      const copy = document.querySelector<HTMLElement>('[data-testid="message-copy"]');
      const headStyle = getComputedStyle(element);
      const titleStyle = title === null ? null : getComputedStyle(title);
      const timeStyle = time === null ? null : getComputedStyle(time);
      const rect = (node: HTMLElement | null, edge: "left" | "right"): number =>
        node === null ? -1 : Math.round(node.getBoundingClientRect()[edge]);
      return {
        titleText: title?.textContent ?? "",
        titleColor: titleStyle?.color ?? "",
        titleWeight: titleStyle?.fontWeight ?? "",
        titleSize: titleStyle?.fontSize ?? "",
        titleLine: titleStyle?.lineHeight ?? "",
        height: Math.round(headBox.height),
        paddingLeft: Math.round(Number.parseFloat(headStyle.paddingLeft)),
        paddingRight: Math.round(Number.parseFloat(headStyle.paddingRight)),
        markDisplay: mark === null ? "absent" : getComputedStyle(mark).display,
        metricsDisplay: metrics === null ? "absent" : getComputedStyle(metrics).display,
        metricsText: metrics?.textContent ?? "",
        titleRight: rect(title, "right"),
        metricsLeft: rect(metrics, "left"),
        metricsRight: rect(metrics, "right"),
        chevronLeft: rect(chevron, "left"),
        chevronRight: rect(chevron, "right"),
        chevronColor: chevron === null ? "" : getComputedStyle(chevron).color,
        chevronTransform: chevron === null ? "" : getComputedStyle(chevron).transform,
        headRight: Math.round(headBox.right),
        headBackground: headStyle.backgroundColor,
        headHoverBackground: "",
        bubbleBottom: bubble === null ? -1 : Math.round(bubble.getBoundingClientRect().bottom),
        bubbleRight: rect(bubble, "right"),
        actionsTop: actions === null ? -1 : Math.round(actions.getBoundingClientRect().top),
        actionsRight: rect(actions, "right"),
        actionsChildren:
          actions === null
            ? []
            : Array.from(actions.children).map((child) => child.getAttribute("data-testid") ?? ""),
        timeText: time?.textContent ?? "",
        timeSize: timeStyle?.fontSize ?? "",
        timeColor: timeStyle?.color ?? "",
        timeRight: rect(time, "right"),
        copyLeft: rect(copy, "left"),
        copyRight: rect(copy, "right"),
      };
    });

  const geometry = await read();
  await head.hover();
  geometry.headHoverBackground = await head.evaluate(
    (element) => getComputedStyle(element).backgroundColor,
  );
  writeFileSync(`${OUT}/align-geometry.json`, `${JSON.stringify(geometry, null, 2)}\n`);

  // 收起态：一行「已完成，用时 …」+ 工具/文件两项统计 + 右端箭头，没有图标。
  expect(geometry.titleText).toMatch(/^已完成，用时 \d+( 分 \d+ 秒| 秒)$/);
  expect(geometry.markDisplay).toBe("none");
  expect(geometry.metricsDisplay).toBe("flex");
  expect(geometry.metricsText).toContain("次工具调用");
  expect(geometry.metricsText).toContain("个文件");
  expect(geometry.metricsText).not.toContain("轮");
  expect(geometry.titleSize).toBe("13px");
  expect(geometry.titleLine).toBe("20px");
  expect(geometry.titleWeight).toBe("500");
  // 标题与时间用次级灰，不再是主色白（参考图里两处同阶灰）。
  expect(geometry.titleColor).toBe("rgb(207, 211, 214)");
  // 统计块并到标题后面（竖线隔开），箭头收在统计块末尾；最右留给回合平均速率。
  expect(geometry.metricsLeft).toBeGreaterThan(geometry.titleRight);
  expect(geometry.chevronLeft).toBeGreaterThan(geometry.metricsRight);
  // 箭头是朝下的「⌄」（参考图），展开后才翻上去。
  expect(geometry.chevronTransform).toMatch(/^none$|^matrix\(1, 0, 0, 1, 0, 0\)$/);
  // 整行仍是可点的 32 高矩形，左右内边距各 8，hover 出淡底。
  expect(geometry.height).toBeGreaterThanOrEqual(32);
  expect(geometry.paddingLeft).toBe(8);
  expect(geometry.paddingRight).toBe(8);
  expect(geometry.headHoverBackground).not.toBe(geometry.headBackground);

  // 用户气泡下方：时间在前、复制在后，右缘与气泡右缘对齐，间距不超过 8。
  expect(geometry.actionsChildren.slice(0, 2)).toEqual(["message-time", "message-copy"]);
  expect(geometry.timeText).toMatch(/^\d{1,2} 月 \d{1,2} 日 \d{2}:\d{2}$/);
  expect(geometry.timeSize).toBe("12px");
  expect(geometry.timeColor).toBe("rgb(173, 178, 184)");
  expect(geometry.actionsTop).toBeGreaterThanOrEqual(geometry.bubbleBottom);
  expect(geometry.actionsTop - geometry.bubbleBottom).toBeLessThanOrEqual(8);
  expect(Math.abs(geometry.actionsRight - geometry.bubbleRight)).toBeLessThanOrEqual(2);
  expect(geometry.copyLeft - geometry.timeRight).toBeGreaterThanOrEqual(4);
  // 时间是行首，复制紧跟其后（右侧还有「跳到事件」，行右缘仍贴气泡）。
  expect(geometry.copyRight).toBeLessThan(geometry.actionsRight);
  expect(geometry.actionsRight - geometry.copyRight).toBeLessThanOrEqual(30);

  // 截走 hover 态的淡底，拍静置的收起态。
  await page.mouse.move(4, 4);
  for (const width of [1440, 1024, 720]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({ path: `${OUT}/align-${width}.png`, fullPage: false });
  }

  // 展开后箭头翻上去（180 度），指标行重新出现。
  await page.setViewportSize({ width: 1440, height: 900 });
  await group.getByTestId("interaction-title").click();
  const expanded = await read();
  expect(expanded.chevronTransform).toBe("matrix(-1, 0, 0, -1, 0, 0)");
  expect(expanded.metricsDisplay).not.toBe("none");
});
