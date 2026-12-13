import { expect, test, type APIRequestContext, type APIResponse, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };

// 控制面按 peer 限流 120 次变更请求/60s；本文件排在最后，整轮 E2E 的变更请求会先耗掉额度。
// 只在本文件里对 429 RATE_LIMITED 退避一次，不改被测代码。
async function mutating(
  request: APIRequestContext,
  method: "post" | "delete",
  path: string,
  data?: Record<string, unknown>,
): Promise<APIResponse> {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const response =
      method === "post"
        ? await request.post(path, { headers: HEADERS, data })
        : await request.delete(path, { headers: HEADERS });
    if (response.status() !== 429) return response;
    const retryAfter = Number(response.headers()["retry-after"] ?? "1");
    await new Promise((resolve) => setTimeout(resolve, Math.min(retryAfter, 20) * 1000));
  }
  return await request.post(path, { headers: HEADERS, data });
}

test.setTimeout(120_000);
test.use({ permissions: ["clipboard-read", "clipboard-write"] });

let sessionId = "";

test.beforeAll(async ({ request }) => {
  const workspace = `${process.cwd()}/.e2e/ws-v3-render`;
  const { mkdirSync, writeFileSync } = await import("node:fs");
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await mutating(request, "post", "/api/sessions", {
    provider: "mock",
    fixture: "e2e/fixtures/v3-render.json",
    workspace,
    approval: "auto",
  });
  expect(response.status()).toBe(201);
  sessionId = ((await response.json()) as { session_id: string }).session_id;
});

test.afterAll(async ({ request }) => {
  if (sessionId !== "") {
    await mutating(request, "delete", `/api/sessions/${sessionId}`).catch(() => undefined);
  }
});

async function runTurn(request: APIRequestContext): Promise<void> {
  const sent = await mutating(request, "post", `/api/sessions/${sessionId}/messages`, {
    content: "开始",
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
}

async function open(page: Page): Promise<void> {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

test("正文 Markdown 子集、原始 HTML 字面与危险链接不成链", async ({ page, request }) => {
  await runTurn(request);
  await open(page);

  const body = page.getByTestId("markdown-body").last();
  await expect(body.locator("h2")).toHaveText("渲染检查");
  await expect(body.locator("ul > li")).toHaveCount(2);
  await expect(body.locator("strong")).toHaveText("第二项");
  await expect(body.locator("table th")).toHaveCount(2);
  await expect(body.locator("table td")).toHaveCount(2);
  await expect(body).not.toContainText("##");
  await expect(body).not.toContainText("**");

  await expect(page.locator("img")).toHaveCount(0);
  await expect(body).toContainText("<img src=x onerror=alert(1)>");
  await expect(page.locator('a[href^="javascript"]')).toHaveCount(0);
  await expect(body).toContainText("[坏](javascript:alert(1))");
});

test("代码块与图标按钮：语言标签、横向滚动、复制回显、可访问名", async ({ page, request }) => {
  await runTurn(request);
  await open(page);

  await expect(page.getByTestId("code-lang").last()).toHaveText("ts");
  const body = page.getByTestId("code-body").last();
  const overflow = await body.evaluate((element) => ({
    scrollWidth: element.scrollWidth,
    clientWidth: element.clientWidth,
    whiteSpace: getComputedStyle(element).whiteSpace,
  }));
  expect(overflow.scrollWidth).toBeGreaterThan(overflow.clientWidth);
  expect(overflow.whiteSpace).toBe("pre");

  const copy = page.getByTestId("code-copy").last();
  await expect(copy).toHaveAttribute("aria-label", "复制代码");
  await copy.click();
  const feedback = page.getByTestId("copy-feedback").last();
  await expect(feedback).toBeVisible();
  expect(await feedback.evaluate((element) => getComputedStyle(element).animationName)).toBe(
    "copy-feedback",
  );
  expect(await feedback.evaluate((element) => getComputedStyle(element).animationDuration)).toBe(
    "1s",
  );
  await expect(copy).toHaveAttribute("aria-label", "已复制");
  await expect(copy).toHaveAttribute("aria-label", "复制代码", { timeout: 5_000 });

  for (const testId of ["composer-send", "message-source"]) {
    const button = page.getByTestId(testId).last();
    await expect(button).toHaveAttribute("aria-label", /.+/);
    await expect(button).toHaveAttribute("title", /.+/);
    expect((await button.textContent())?.trim()).toBe("");
    const box = await button.boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
  }
});

test("减少动效下复制回显仍然可见（动画只当计时器，不是位移）", async ({ page, request }) => {
  await runTurn(request);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page);

  const copy = page.getByTestId("code-copy").last();
  await copy.click();
  await expect(copy).toHaveAttribute("aria-label", "已复制");
  // 0.3s 后仍在：回显没有因为动效被削弱而瞬间消失。
  await page.waitForTimeout(300);
  await expect(copy).toHaveAttribute("aria-label", "已复制");
  const style = await page
    .getByTestId("copy-feedback")
    .last()
    .evaluate((element) => {
      const computed = getComputedStyle(element);
      return {
        animationName: computed.animationName,
        animationDuration: computed.animationDuration,
        transform: computed.transform,
      };
    });
  expect(style.animationName).toBe("copy-feedback");
  expect(style.animationDuration).toBe("1s");
  expect(style.transform).toBe("none");
  await expect(copy).toHaveAttribute("aria-label", "复制代码", { timeout: 5_000 });
});

test("流式未闭合围栏：同一代码块收拢且画布不跳", async ({ page, request }) => {
  await open(page);
  const canvas = page.getByTestId("canvas-current");
  const before = await canvas.evaluate((element) => element.scrollTop);
  const beforeBlocks = await page.getByTestId("code-block").count();
  const sent = await mutating(request, "post", `/api/sessions/${sessionId}/messages`, {
    content: "再输出一次",
  });
  expect(sent.status()).toBe(202);

  await expect
    .poll(async () => page.getByTestId("code-block").count(), { timeout: 30_000 })
    .toBe(beforeBlocks + 1);
  await expect(page.getByTestId("code-body").last()).toContainText("const second = 2;");
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 30_000 });
  const after = await canvas.evaluate((element) => element.scrollTop);
  expect(Math.abs(after - before)).toBeLessThanOrEqual(1);
});
