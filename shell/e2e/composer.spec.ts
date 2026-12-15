import { expect, test, type APIRequestContext } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const FIXTURE = "e2e/fixtures/turns.json";

const active = new Set<string>();

async function seed(api: APIRequestContext, name: string): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: { provider: "mock", fixture: FIXTURE, workspace: `${process.cwd()}/.e2e/${name}` },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function close(api: APIRequestContext, sessionId: string): Promise<void> {
  await api
    .delete(`/api/sessions/${sessionId}`, {
      headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    })
    .catch(() => undefined);
  active.delete(sessionId);
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) await close(request, sessionId);
});

test("空白不发，Enter 发送，Shift+Enter 换行", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-composer");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  const posts: string[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST" && sent.url().includes("/messages")) {
      posts.push(sent.url());
    }
  });

  const input = page.getByTestId("composer-input");
  await expect(input).toBeEnabled();
  await input.fill("   ");
  await input.press("Enter");
  await expect(page.getByTestId("pending-message")).toHaveCount(0);
  expect(posts).toEqual([]);

  await input.fill("第一行");
  await input.press("Shift+Enter");
  await expect(input).toHaveValue("第一行\n");

  await input.press("Enter");
  await expect(
    page.locator('[data-testid="pending-message"], [data-testid="message-row"]').filter({
      hasText: "第一行",
    }),
  ).toHaveCount(1);
  await expect(input).toHaveValue("");

  // 输入卡几何、底行顺序、圆形按钮与卡下统计行（复用同一会话，少一次变更请求）。
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 20_000 });
  const card = page.getByTestId("composer-card");
  await expect(card).toBeVisible();

  const cardStyle = await card.evaluate((element) => {
    const computed = getComputedStyle(element);
    return {
      radius: computed.borderTopLeftRadius,
      borderTop: computed.borderTopWidth,
      background: computed.backgroundColor,
      paddingTop: computed.paddingTop,
      rowGap: computed.rowGap,
      overflowX: computed.overflowX,
      overflowY: computed.overflowY,
    };
  });
  const surface = await page.evaluate(() => {
    const raw = getComputedStyle(document.documentElement).getPropertyValue("--surface").trim();
    const [r, g, b] = raw.split(/\s+/).map(Number);
    return `rgb(${r}, ${g}, ${b})`;
  });
  expect(cardStyle.radius).toBe("8px");
  expect(cardStyle.borderTop).toBe("1px");
  expect(cardStyle.background).toBe(surface);
  expect(cardStyle.paddingTop).toBe("8px");
  expect(cardStyle.rowGap).toBe("12px");
  expect(cardStyle.overflowX).not.toBe("hidden");
  expect(cardStyle.overflowY).not.toBe("hidden");

  const inputStyle = await input.evaluate((element) => {
    const computed = getComputedStyle(element);
    return {
      borderTop: computed.borderTopWidth,
      borderRight: computed.borderRightWidth,
      borderBottom: computed.borderBottomWidth,
      borderLeft: computed.borderLeftWidth,
      background: computed.backgroundColor,
      minHeight: computed.minHeight,
      fontSize: computed.fontSize,
      lineHeight: computed.lineHeight,
      paddingTop: computed.paddingTop,
      paddingRight: computed.paddingRight,
      paddingBottom: computed.paddingBottom,
      paddingLeft: computed.paddingLeft,
    };
  });
  for (const key of ["borderTop", "borderRight", "borderBottom", "borderLeft"] as const) {
    expect(inputStyle[key]).toBe("0px");
  }
  expect(inputStyle.background).toBe("rgba(0, 0, 0, 0)");
  expect(inputStyle.minHeight).toBe("36px");
  expect(inputStyle.fontSize).toBe("14px");
  expect(inputStyle.lineHeight).toBe("24px");
  expect(inputStyle.paddingTop).toBe("4px");
  expect(inputStyle.paddingRight).toBe("8px");
  expect(inputStyle.paddingBottom).toBe("0px");
  expect(inputStyle.paddingLeft).toBe("14px");

  const tools = card.locator(".composer-tools");
  const toolsStyle = await tools.evaluate((element) => {
    const computed = getComputedStyle(element);
    return {
      justifyContent: computed.justifyContent,
      gap: computed.gap,
      paddingTop: computed.paddingTop,
      paddingRight: computed.paddingRight,
      paddingBottom: computed.paddingBottom,
      paddingLeft: computed.paddingLeft,
    };
  });
  expect(toolsStyle.justifyContent).toBe("space-between");
  expect(toolsStyle.gap).toBe("8px");
  expect(toolsStyle.paddingTop).toBe("4px");
  expect(toolsStyle.paddingRight).toBe("8px");
  expect(toolsStyle.paddingBottom).toBe("8px");
  expect(toolsStyle.paddingLeft).toBe("8px");

  // 上下层与卡下统计：输入在底行上方，统计行在卡下方且不重叠。
  const cardBox = await card.boundingBox();
  const inputBox = await input.boundingBox();
  const toolsBox = await tools.boundingBox();
  const usageBox = await page.getByTestId("usage-bar").boundingBox();
  expect(cardBox).not.toBeNull();
  expect(inputBox).not.toBeNull();
  expect(toolsBox).not.toBeNull();
  expect(usageBox).not.toBeNull();
  expect((inputBox?.y ?? 0) + (inputBox?.height ?? 0)).toBeLessThanOrEqual((toolsBox?.y ?? 0) + 1);
  expect((usageBox?.y ?? 0) + 1).toBeGreaterThanOrEqual(
    (cardBox?.y ?? 0) + (cardBox?.height ?? 0) - 2,
  );
  expect(Math.abs((inputBox?.width ?? 0) - ((cardBox?.width ?? 0) - 2))).toBeLessThanOrEqual(2);

  // 底行顺序：权限在左、模型在中、发送在右；发送是 32×32 圆形。
  const permission = await page.getByTestId("permission-select").boundingBox();
  const model = await page.getByTestId("model-select").boundingBox();
  const send = await page.getByTestId("composer-send").boundingBox();
  expect(permission).not.toBeNull();
  expect(model).not.toBeNull();
  expect(send).not.toBeNull();
  expect((permission?.x ?? 0) < (model?.x ?? 0)).toBe(true);
  expect((model?.x ?? 0) < (send?.x ?? 0)).toBe(true);
  expect(send?.width).toBe(32);
  expect(send?.height).toBe(32);
  await expect(page.getByTestId("permission-select")).toHaveAttribute("title", /^权限：.+/);
  await expect(page.getByTestId("model-select")).toHaveAttribute("title", /^模型：.+/);
  const sendRadius = await page
    .getByTestId("composer-send")
    .evaluate((element) => getComputedStyle(element).borderTopLeftRadius);
  expect(parseFloat(sendRadius)).toBeGreaterThanOrEqual(16);
  await expect(page.getByTestId("composer-send")).toHaveAttribute("aria-label", "发送");

  // 容器查询：.composer-tools 内容宽 460px 只留图标、461px 恢复文案。
  await tools.evaluate((element) => {
    const node = element as HTMLElement;
    node.style.boxSizing = "content-box";
    node.style.width = "460px";
  });
  await expect(page.getByTestId("model-label")).toHaveCSS("display", "none");
  await expect(page.getByTestId("permission-label")).toHaveCSS("display", "none");
  await tools.evaluate((element) => {
    (element as HTMLElement).style.width = "461px";
  });
  await expect(page.getByTestId("model-label")).not.toHaveCSS("display", "none");
  await expect(page.getByTestId("permission-label")).not.toHaveCSS("display", "none");
});

test("429 SESSION_BUSY 显示上一条还在跑并保留草稿", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-busy");
  await page.route("**/api/sessions/*/messages", (route) =>
    route.fulfill({
      status: 429,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "SESSION_BUSY", detail: "会话的待跑队列已满" },
      }),
    }),
  );

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  const input = page.getByTestId("composer-input");
  await input.fill("草稿");
  await input.press("Enter");

  await expect(page.getByTestId("composer-error")).toContainText("上一条还在跑");
  await expect(input).toHaveValue("草稿");
});

test("queued: true 显示已排队且不丢消息", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-queued");
  await page.route("**/api/sessions/*/messages", (route) =>
    route.fulfill({
      status: 202,
      contentType: "application/json",
      body: JSON.stringify({ turn_id: null, cursor: 3, queued: true }),
    }),
  );

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  const input = page.getByTestId("composer-input");
  await input.fill("排队消息");
  await input.press("Enter");

  await expect(page.getByTestId("pending-message")).toContainText("排队消息");
  await expect(page.getByTestId("pending-queued")).toHaveText("已排队");
});

test("已结束会话 Composer 禁用并说明只读", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-ended");
  await close(request, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await expect(page.getByTestId("composer-ended")).toContainText("会话已结束（只读）");
  await expect(page.getByTestId("composer-input")).toBeDisabled();
  // 只读态不出现发送/停止按钮，唯一主动作是「继续此会话」（S4 spec）。
  await expect(page.getByTestId("composer-send")).toHaveCount(0);
  await expect(page.getByTestId("composer-stop")).toHaveCount(0);
});
