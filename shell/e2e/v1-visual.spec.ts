import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { expandTurns, revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const FIXTURE = "e2e/fixtures/v1-visual.json";
const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
): Promise<{ sessionId: string; workspace: string }> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture: FIXTURE, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return { sessionId: body.session_id, workspace };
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

/** 把 `--token` 的三元组解析成 Chromium 的 rgb(...) 形式。 */
async function token(page: Page, name: string): Promise<string> {
  const raw = await page.evaluate(
    (tokenName) => getComputedStyle(document.documentElement).getPropertyValue(tokenName).trim(),
    name,
  );
  const [r, g, b] = raw.split(/\s+/).map(Number);
  return `rgb(${r}, ${g}, ${b})`;
}

async function computed(locator: Locator, props: string[]): Promise<Record<string, string>> {
  return locator.evaluate((element, list) => {
    const style = getComputedStyle(element);
    return Object.fromEntries(list.map((prop) => [prop, style.getPropertyValue(prop)])) as Record<
      string,
      string
    >;
  }, props);
}

async function height(locator: Locator): Promise<number> {
  return locator.evaluate((element) => element.getBoundingClientRect().height);
}

async function chevronIsAt90(locator: Locator): Promise<boolean> {
  return locator.evaluate((element) => {
    const matrix = getComputedStyle(element).transform;
    if (matrix === "none") return false;
    const [a, b] = matrix.replace(/^matrix\(|\)$/g, "").split(",").map(Number);
    return Math.abs((Math.atan2(b, a) * 180) / Math.PI - 90) <= 1;
  });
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

test("层级缩进：轮标题自然左对齐，过程行标题从图标右侧起排，只有末端展开体缩进", async ({
  page,
  request,
}) => {
  const { sessionId } = await seed(request, "ws-v1-indent");
  await runTurn(request, sessionId);
  await open(page, sessionId);
  await expandTurns(page);

  const turn = page.getByTestId("turn-block").last();
  const left = async (locator: ReturnType<typeof page.getByTestId>) => {
    const box = await locator.boundingBox();
    expect(box).not.toBeNull();
    return box!.x;
  };

  // 轮标题删掉系统图标后从画布左缘起排；过程行标题仍从 16px 图标 + 8px 间距右侧起排。
  const blockX = await left(page.getByTestId("turn-block").last());
  const headX = await left(turn.getByTestId("turn-group-title"));
  expect(headX).toBeCloseTo(blockX, 0);
  expect(await left(turn.getByTestId("reasoning-row-title").last())).toBeGreaterThan(headX + 8);
  expect(await left(turn.getByTestId("tool-row-title").last())).toBeGreaterThan(headX + 8);

  // 轮体与过程行容器不再引入额外左缩进。
  const bodyBox = await turn.locator('[role="region"]').boundingBox();
  expect(bodyBox).not.toBeNull();
  expect(bodyBox!.x).toBeCloseTo(blockX, 0);

  // 只有末端节点展开后的内容缩进。
  const toolRow = turn.getByTestId("tool-row").last();
  await toolRow.locator("button[aria-expanded]").click();
  const detailX = await left(toolRow.getByTestId("tool-details"));
  expect(detailX).toBeGreaterThan(headX + 8);
});

test("过程行：20px 摘要行、hover 只升文字无底色、展开体无引导线", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v1-visual");
  await runTurn(request, sessionId);
  await open(page, sessionId);
  await expandTurns(page);
  await page.mouse.move(0, 0);

  const toolSurface = page.getByTestId("tool-row-surface").last();
  const reasoningSurface = page.getByTestId("reasoning-row-surface").last();
  await expect(toolSurface).toBeVisible();
  await expect(reasoningSurface).toBeVisible();

  // 静置无卡片：思考行 20px；带 24px「详情」按钮的工具行 24px。四边无边框、无阴影、0 圆角、透明底。
  expect(await height(reasoningSurface)).toBeGreaterThanOrEqual(19);
  expect(await height(reasoningSurface)).toBeLessThanOrEqual(21);
  expect(await height(toolSurface)).toBeGreaterThanOrEqual(23);
  expect(await height(toolSurface)).toBeLessThanOrEqual(25);
  for (const surface of [toolSurface, reasoningSurface]) {
    const style = await computed(surface, [
      "border-top-width",
      "border-right-width",
      "border-bottom-width",
      "border-left-width",
      "border-radius",
      "box-shadow",
      "background-color",
    ]);
    expect(style["border-top-width"]).toBe("0px");
    expect(style["border-right-width"]).toBe("0px");
    expect(style["border-bottom-width"]).toBe("0px");
    expect(style["border-left-width"]).toBe("0px");
    expect(style["border-radius"]).toBe("0px");
    expect(style["box-shadow"]).toBe("none");
    expect(style["background-color"]).toBe("rgba(0, 0, 0, 0)");
  }

  // 过程行图标与首行文字中心对齐（±1px）：行高不同（20 / 24）也不许偏。
  for (const testId of ["tool-row", "reasoning-row"]) {
    const iconBox = await page.getByTestId(`${testId}-icon`).last().boundingBox();
    const titleBox = await page.getByTestId(`${testId}-title`).last().boundingBox();
    expect(iconBox, `${testId} 图标`).not.toBeNull();
    expect(titleBox, `${testId} 标题`).not.toBeNull();
    const delta = Math.abs(
      iconBox!.y + iconBox!.height / 2 - (titleBox!.y + titleBox!.height / 2),
    );
    expect(delta, `${testId} 中心差`).toBeLessThanOrEqual(1);
  }

  const summary = page.getByTestId("tool-row-summary").last();
  const icon = page.getByTestId("tool-row-icon").last();
  const fg = await token(page, "--fg");
  const tertiary = await token(page, "--fg-muted");

  // 步骤标题常驻 label-primary；hover 只加下划线，不铺底色。
  await toolSurface.hover();
  await expect
    .poll(async () => (await computed(toolSurface, ["background-color"]))["background-color"])
    .toBe("rgba(0, 0, 0, 0)");
  expect((await computed(summary, ["color"]))["color"]).toBe(fg);
  expect((await computed(icon, ["color"]))["color"]).toBe(tertiary);

  // 展开体缩进由过程行自己承担（不再有 step 层的外缩进）：4px 内距、不套卡片。
  const toolRow = page.getByTestId("tool-row").last();
  await toolRow.locator("button[aria-expanded]").click();
  await expect(toolRow.locator("button[aria-expanded]")).toHaveAttribute("aria-expanded", "true");
  const region = toolRow.locator('[role="region"]');
  await expect(region).toBeVisible();
  const body = await computed(region, [
    "margin-left",
    "border-left-width",
    "padding-top",
    "padding-right",
    "padding-bottom",
    "padding-left",
    "background-color",
    "border-radius",
  ]);
  expect(body["margin-left"]).toBe("0px");
  expect(body["border-left-width"]).toBe("0px");
  expect(body["padding-top"]).toBe("4px");
  expect(body["padding-right"]).toBe("0px");
  expect(body["padding-bottom"]).toBe("4px");
  expect(body["padding-left"]).toBe("12px");
  expect(body["background-color"]).toBe("rgba(0, 0, 0, 0)");
  expect(body["border-radius"]).toBe("0px");

  // 反向：悬停展开体不得改变摘要颜色。
  await region.hover();
  await expect
    .poll(async () => (await computed(summary, ["color"]))["color"])
    .toBe(fg);
  await expect
    .poll(async () => (await computed(toolSurface, ["background-color"]))["background-color"])
    .toBe("rgba(0, 0, 0, 0)");

  // chevron 是旋转出来的 90°，不是字符替换。
  const chevron = toolRow.locator("svg").last();
  await expect.poll(async () => chevronIsAt90(chevron)).toBe(true);

  // prefers-reduced-motion：不播过渡，但终态仍在。
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const node of [toolSurface, region]) {
    const motion = await computed(node, ["transition-duration"]);
    expect(motion["transition-duration"]).toContain("0s");
  }
  expect((await computed(chevron, ["transition-property"]))["transition-property"]).toBe("none");
  await expect.poll(async () => chevronIsAt90(chevron)).toBe(true);
});

test("正文层级：动作按钮不展开、命中区 ≥24px", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v1-visual-static");
  await runTurn(request, sessionId);
  await open(page, sessionId);
  await expandTurns(page);

  // 轮标题与过程行标题都用同一套字体；轮标题行不再挂用时、速率或次数。
  const titleStyle = await computed(page.getByTestId("turn-group-title"), [
    "font-size",
    "line-height",
    "font-weight",
  ]);
  expect(titleStyle["font-size"]).toBe("13px");
  expect(titleStyle["line-height"]).toBe("20px");
  expect(titleStyle["font-weight"]).toBe("500");
  await expect(page.getByTestId("turn-group-meta")).toHaveCount(0);
  await expect(page.getByTestId("turn-elapsed")).toHaveCount(0);

  // 助手正文直接排在画布上；用户消息是一块单一底色。
  const assistant = page
    .locator('[data-testid="message-row"][data-role="assistant"] .msg-body')
    .last();
  const user = page.locator('[data-testid="message-row"][data-role="user"]').last();
  const body = await computed(assistant, [
    "background-color",
    "border-top-width",
    "border-left-width",
    "border-radius",
    "color",
  ]);
  expect(body["background-color"]).toBe("rgba(0, 0, 0, 0)");
  expect(body["border-top-width"]).toBe("0px");
  expect(body["border-left-width"]).toBe("0px");
  expect(body["border-radius"]).toBe("0px");
  expect(body["color"]).toBe(await token(page, "--label-secondary"));
  const bubble = user.locator(".bubble");
  const userStyle = await computed(bubble, [
    "background-color",
    "border-radius",
    "padding-top",
    "padding-left",
    "border-top-width",
    "border-left-width",
  ]);
  expect(userStyle["background-color"]).toBe(await token(page, "--bubble"));
  expect(userStyle["border-radius"]).toBe("20px");
  expect(userStyle["padding-top"]).toBe("8px");
  expect(userStyle["padding-left"]).toBe("12px");
  expect(userStyle["border-top-width"]).toBe("0px");
  expect(userStyle["border-left-width"]).toBe("0px");

  // 动作按钮是 ghost：静置无边框、命中区 ≥24px、点击不展开所在行。
  const toolRow = page.getByTestId("tool-row").last();
  const details = page.getByTestId("tool-details").last();
  expect(await height(details)).toBeGreaterThanOrEqual(24);
  expect((await computed(details, ["border-top-width"]))["border-top-width"]).toBe("0px");
  await details.click();
  await expect(toolRow.locator("button[aria-expanded]")).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");
  await expect(page.getByTestId("right-tab-tool")).toHaveAttribute("aria-selected", "true");

  // 命令结果也是静默行：无边框、透明底、次级文字。
  await page.getByTestId("composer-input").fill("/");
  await page.getByTestId("slash-command").first().click();
  await page.getByTestId("composer-input").press("Enter");
  const result = page.getByTestId("command-result");
  await expect(result).toBeVisible({ timeout: 15_000 });
  const resultStyle = await computed(result, [
    "border-top-width",
    "border-right-width",
    "border-bottom-width",
    "border-left-width",
    "background-color",
    "color",
  ]);
  expect(resultStyle["border-top-width"]).toBe("0px");
  expect(resultStyle["border-right-width"]).toBe("0px");
  expect(resultStyle["border-bottom-width"]).toBe("0px");
  expect(resultStyle["border-left-width"]).toBe("0px");
  expect(resultStyle["background-color"]).toBe("rgba(0, 0, 0, 0)");
  expect(resultStyle["color"]).toBe(await token(page, "--fg-muted"));
});

test("重试与被打断尝试不套卡片，琥珀文字保留", async ({ page }) => {
  await open(page, "feedfacefeedfacefeedfacefeedface");
  await expandTurns(page);

  for (const testId of ["retry-row", "attempt-row"]) {
    const node = page.getByTestId(testId);
    await expect(node).toBeVisible();
    const style = await computed(node, [
      "border-top-width",
      "border-right-width",
      "border-bottom-width",
      "border-left-width",
      "background-color",
    ]);
    expect(style["border-top-width"], testId).toBe("0px");
    expect(style["border-right-width"], testId).toBe("0px");
    expect(style["border-bottom-width"], testId).toBe("0px");
    expect(style["border-left-width"], testId).toBe("0px");
    expect(style["background-color"], testId).toBe("rgba(0, 0, 0, 0)");
  }
  expect((await computed(page.getByTestId("attempt-row"), ["color"]))["color"]).toBe(
    await token(page, "--a-300"),
  );
});
