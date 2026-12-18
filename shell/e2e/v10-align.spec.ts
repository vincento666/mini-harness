import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { ensureDir, saveJson, shot } from "./evidence";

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
  iconDisplay: string;
  iconKind: string | null;
  hasMetrics: boolean;
  hasRate: boolean;
  hasElapsed: boolean;
  titleRight: number;
  titleCenterY: number;
  chevronLeft: number;
  chevronRight: number;
  chevronCenterY: number;
  chevronColor: string;
  chevronAngle: number;
  headLeft: number;
  headRight: number;
  canvasLeft: number;
  canvasRight: number;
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
 * dsh 参考图（ref-0e211ed3）复核：轮标题是一行内联文字 + 箭头，行尾不放用时/速率/统计；
 * 气泡下方先时间后复制。
 */
test("轮标题收起态与用户气泡动作按参考图对齐", async ({ page, request }) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(request, "ws-v10-align", "e2e/fixtures/v5-interaction.json");
  await request.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "帮我读笔记并写一份摘要" },
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, sessionId);

  const turn = page.getByTestId("turn-group").last();
  await expect(turn).toHaveAttribute("data-running", "false", { timeout: 20_000 });
  await expect(turn.getByTestId("turn-title-button")).toHaveAttribute("aria-expanded", "false");

  const read = (): Promise<Geometry> =>
    turn.evaluate((element): Geometry => {
      const headBox = element.getBoundingClientRect();
      const title = element.querySelector<HTMLElement>('[data-testid="turn-group-title"]');
      const icon = element.querySelector<HTMLElement>('[data-testid="turn-group-icon"]');
      const chevron = element.querySelector<HTMLElement>(".turn-chev");
      const canvas = element.closest(".messages");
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
      const centerY = (node: HTMLElement | null): number => {
        if (node === null) return -1;
        const box = node.getBoundingClientRect();
        return Math.round(box.top + box.height / 2);
      };
      // 箭头角度：旋转矩阵解出来，避免依赖浮点串。
      let angle = Number.NaN;
      if (chevron !== null) {
        const matrix = getComputedStyle(chevron).transform;
        if (matrix !== "none") {
          const [a, b] = matrix.replace(/^matrix\(|\)$/g, "").split(",").map(Number);
          angle = Math.round((Math.atan2(b, a) * 180) / Math.PI);
        }
      }
      return {
        titleText: title?.textContent ?? "",
        titleColor: titleStyle?.color ?? "",
        titleWeight: titleStyle?.fontWeight ?? "",
        titleSize: titleStyle?.fontSize ?? "",
        titleLine: titleStyle?.lineHeight ?? "",
        height: Math.round(headBox.height),
        paddingLeft: Math.round(Number.parseFloat(headStyle.paddingLeft)),
        paddingRight: Math.round(Number.parseFloat(headStyle.paddingRight)),
        iconDisplay: icon === null ? "absent" : getComputedStyle(icon).display,
        iconKind: icon?.getAttribute("data-icon") ?? null,
        hasMetrics:
          element.querySelector('[data-testid="interaction-metrics"]') !== null ||
          element.querySelector('[data-testid="interaction-metric-toolCalls"]') !== null,
        hasRate: element.querySelector('[data-testid="interaction-rate"]') !== null,
        hasElapsed:
          element.querySelector('[data-testid="interaction-elapsed"]') !== null ||
          element.querySelector('[data-testid="turn-elapsed"]') !== null,
        titleRight: rect(title, "right"),
        titleCenterY: centerY(title),
        chevronLeft: rect(chevron, "left"),
        chevronRight: rect(chevron, "right"),
        chevronCenterY: centerY(chevron),
        chevronColor: chevron === null ? "" : getComputedStyle(chevron).color,
        chevronAngle: angle,
        headLeft: Math.round(headBox.left),
        headRight: Math.round(headBox.right),
        canvasLeft: canvas === null ? -1 : Math.round(canvas.getBoundingClientRect().left),
        canvasRight: canvas === null ? -1 : Math.round(canvas.getBoundingClientRect().right),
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
  // hover 只对标题文字生效：行容器与行尾空白不再响应。
  await turn.getByTestId("turn-title-button").hover();
  const restColor = geometry.titleColor;
  const hoveredColor = await page
    .getByTestId("turn-group-title")
    .evaluate((element) => getComputedStyle(element).color);
  saveJson(OUT, `align-geometry.json`, geometry);

  // 收起态：一行事件语义标题 + 箭头，行尾没有用时、速率或统计。
  expect(geometry.titleText).toContain("已读取文件");
  expect(geometry.titleText).not.toContain("用时");
  expect(geometry.titleText).not.toContain("token/s");
  expect(geometry.titleText).not.toMatch(/轮|步|次工具调用|\d+ 个文件/);
  expect(geometry.iconDisplay).not.toBe("none");
  expect(geometry.iconKind).toBe("file");
  expect(geometry.hasMetrics).toBe(false);
  expect(geometry.hasRate).toBe(false);
  expect(geometry.hasElapsed).toBe(false);
  expect(geometry.titleSize).toBe("13px");
  expect(geometry.titleLine).toBe("20px");
  expect(geometry.titleWeight).toBe("500");
  // 标题用次级灰，不再是主色白（参考图里两处同阶灰）。
  expect(geometry.titleColor).toBe("rgb(207, 211, 214)");
  // 收起态箭头朝右（›）；展开后转 90° 朝下（⌄），不出现左向或向上箭头。
  expect(geometry.chevronAngle).toBe(0);
  // 标题行 24 高、左右无内边距。
  expect(geometry.height).toBeGreaterThanOrEqual(24);
  expect(geometry.height).toBeLessThanOrEqual(25);
  expect(geometry.paddingLeft).toBe(0);
  expect(geometry.paddingRight).toBe(0);
  // 箭头紧跟标题、同一行居中；标题行与画布左缘对齐。
  expect(geometry.chevronLeft).toBeGreaterThanOrEqual(geometry.titleRight);
  expect(geometry.chevronLeft - geometry.titleRight).toBeLessThanOrEqual(12);
  expect(Math.abs(geometry.chevronCenterY - geometry.titleCenterY)).toBeLessThanOrEqual(2);
  expect(geometry.headLeft - geometry.canvasLeft).toBeLessThanOrEqual(1);
  // 箭头不挂到行尾：它离画布右缘还有大段距离（不是整行右对齐）。
  expect(geometry.canvasRight - geometry.chevronRight).toBeGreaterThan(24);
  // hover 只提亮标题，不铺底色。
  expect(hoveredColor).not.toBe(restColor);
  expect(
    await turn.evaluate((element) => getComputedStyle(element).backgroundColor),
  ).toBe(geometry.headBackground);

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
    await shot(page, OUT, `align-${width}.png`);
  }

  // 展开后箭头翻上去，标题行本身不多出统计文字。
  await page.setViewportSize({ width: 1440, height: 900 });
  await turn.getByTestId("turn-title-button").click();
  await expect(turn).toHaveAttribute("data-open", "true");
  // 展开后箭头转 90° 朝下，标题行本身不多出统计文字。箭头翻转是过渡（100ms），
  // 等它落定再量，否则会读到中间角度。
  await expect
    .poll(async () => (await read()).chevronAngle, { timeout: 2_000 })
    .toBe(90);
  const expanded = await read();
  expect(expanded.titleText).toBe(geometry.titleText);
  expect(expanded.hasMetrics).toBe(false);
  await expect(page.getByTestId("tool-row")).toHaveCount(3);
});
