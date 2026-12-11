import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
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

test("过程行：32px 摘要行、hover 升一档、引导线展开体", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v1-visual");
  await runTurn(request, sessionId);
  await open(page, sessionId);
  await page.getByTestId("task-summary").click();

  const toolSurface = page.getByTestId("tool-row-surface").last();
  const reasoningSurface = page.getByTestId("reasoning-row-surface").last();
  await expect(toolSurface).toBeVisible();
  await expect(reasoningSurface).toBeVisible();

  // 静置无卡片：高度 32–36、四边无边框、无阴影、6px 圆角、透明底。
  for (const surface of [toolSurface, reasoningSurface]) {
    expect(await height(surface)).toBeGreaterThanOrEqual(32);
    expect(await height(surface)).toBeLessThanOrEqual(36);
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
    expect(style["border-radius"]).toBe("6px");
    expect(style["box-shadow"]).toBe("none");
    expect(style["background-color"]).toBe("rgba(0, 0, 0, 0)");
  }

  // 任务头允许统计行换行：高度落在 [32, 72]。
  const taskHeight = await height(page.getByTestId("task-summary-surface"));
  expect(taskHeight).toBeGreaterThanOrEqual(32);
  expect(taskHeight).toBeLessThanOrEqual(72);
  // 统计行必须是摘要行内的第二行，不能挤回第一行。
  const statsBox = await page.getByTestId("task-stats").boundingBox();
  const timingBox = await page.getByTestId("task-timing").boundingBox();
  expect(statsBox).not.toBeNull();
  expect(timingBox).not.toBeNull();
  expect(statsBox!.y).toBeGreaterThan(timingBox!.y + timingBox!.height - 1);

  const summary = page.getByTestId("tool-row-summary").last();
  const icon = toolSurface.locator('span[aria-hidden="true"]').first();
  const hover = await token(page, "--surface-hover");
  const fg = await token(page, "--fg");
  const secondary = await token(page, "--fg-secondary");

  // hover 只升一档：底色变 --surface-hover，摘要升到 --fg，图标同色。
  await toolSurface.hover();
  await expect
    .poll(async () => (await computed(toolSurface, ["background-color"]))["background-color"])
    .toBe(hover);
  await expect.poll(async () => (await computed(summary, ["color"]))["color"]).toBe(fg);
  expect((await computed(icon, ["color"]))["color"]).toBe(
    (await computed(summary, ["color"]))["color"],
  );

  // 展开体用 24px 缩进 + 1px 引导线，不再套卡片。
  const toolRow = page.getByTestId("tool-row").last();
  await toolRow.locator("button[aria-expanded]").click();
  await expect(toolRow.locator("button[aria-expanded]")).toHaveAttribute("aria-expanded", "true");
  const region = toolRow.locator('[role="region"]');
  await expect(region).toBeVisible();
  const body = await computed(region, [
    "margin-left",
    "border-left-width",
    "padding-top",
    "padding-bottom",
    "background-color",
    "border-radius",
  ]);
  expect(body["margin-left"]).toBe("24px");
  expect(body["border-left-width"]).toBe("1px");
  expect(body["padding-top"]).toBe("4px");
  expect(body["padding-bottom"]).toBe("4px");
  expect(body["background-color"]).toBe("rgba(0, 0, 0, 0)");
  expect(body["border-radius"]).toBe("0px");

  // 反向：悬停展开体不得把摘要提亮。
  await region.hover();
  await expect
    .poll(async () => (await computed(summary, ["color"]))["color"])
    .toBe(secondary);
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

test("正文层级与静态任务头：动作按钮不展开、命中区 ≥24px", async ({ page, request }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [
      SETTINGS_KEY,
      JSON.stringify({
        profiles: [],
        defaults: { preset: "standard" },
        display: { autoCollapse: false, theme: "system", showCodes: false },
      }),
    ] as const,
  );
  const { sessionId } = await seed(request, "ws-v1-visual-static");
  await runTurn(request, sessionId);
  await open(page, sessionId);

  // 自动折叠关闭：任务头是静态统计条，没有 disclosure。
  const taskRow = page.getByTestId("task-summary");
  await expect(taskRow.locator("button[aria-expanded]")).toHaveCount(0);
  const taskHeight = await height(page.getByTestId("task-summary-surface"));
  expect(taskHeight).toBeGreaterThanOrEqual(32);
  expect(taskHeight).toBeLessThanOrEqual(72);

  // 时间用等宽数字。
  await expect(page.getByTestId("task-timing")).toBeVisible();
  const timing = await computed(page.getByTestId("task-timing"), ["font-variant-numeric"]);
  expect(timing["font-variant-numeric"]).toContain("tabular-nums");

  // 助手正文直接排在画布上；用户消息是一块单一底色。
  const assistant = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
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
  expect(body["color"]).toBe(await token(page, "--fg"));
  expect((await computed(user, ["background-color"]))["background-color"]).toBe(
    await token(page, "--surface-raised"),
  );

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
  await page.getByTestId("task-summary").click();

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
