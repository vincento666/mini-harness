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

test("正文排版节奏、链接点线与用户消息气泡几何", async ({ page, request }) => {
  const { mkdirSync } = await import("node:fs");
  const workspace = `${process.cwd()}/.e2e/ws-v6-markdown`;
  mkdirSync(workspace, { recursive: true });
  const created = await mutating(request, "post", "/api/sessions", {
    provider: "mock",
    fixture: "e2e/fixtures/v6-markdown.json",
    workspace,
    approval: "auto",
  });
  expect(created.status()).toBe(201);
  const id = ((await created.json()) as { session_id: string }).session_id;
  try {
    const sent = await mutating(request, "post", `/api/sessions/${id}/messages`, { content: "开始" });
    expect(sent.status()).toBe(202);
    await expect
      .poll(
        async () => {
          const response = await request.get("/api/sessions", { headers: HEADERS });
          const body = (await response.json()) as {
            sessions: Array<{ session_id: string; status: string }>;
          };
          return body.sessions.find((item) => item.session_id === id)?.status ?? "missing";
        },
        { timeout: 30_000 },
      )
      .toBe("idle");

    await page.addInitScript(
      ([key, value]) => localStorage.setItem(key, value),
      [TOKEN_KEY, WEB_TOKEN] as const,
    );
    await page.goto("/");
    await page.getByTestId(`session-item-${id}`).click();
    await expect(page.getByTestId("canvas-current")).toBeVisible();

    const body = page.getByTestId("markdown-body").last();
    // 等基线快照与活回流都渲染完成再量几何，避免量到即将被替换掉的节点（detached 节点计算值为空）。
    await expect(page.getByTestId("message-row")).toHaveCount(2);
    await expect(body.locator("h2")).toHaveText("节奏标题");
    const style = (selector: string, props: string[]) =>
      body.locator(selector).first().evaluate((element, list) => {
        const computed = getComputedStyle(element);
        return Object.fromEntries(list.map((prop) => [prop, computed.getPropertyValue(prop)]));
      }, props);
    const pixels = (selector: string, props: string[]) =>
      body.locator(selector).first().evaluate((element, list) => {
        const computed = getComputedStyle(element);
        return Object.fromEntries(
          list.map((prop) => [prop, parseFloat(computed.getPropertyValue(prop))]),
        );
      }, props);

    const p = await pixels("p", ["margin-top", "margin-bottom"]);
    expect(p["margin-top"]).toBeCloseTo(16, 1);
    expect(p["margin-bottom"]).toBeCloseTo(16, 1);
    const h2 = await pixels("h2", ["margin-top", "margin-bottom"]);
    expect(h2["margin-top"]).toBeCloseTo(32, 1);
    expect(h2["margin-bottom"]).toBeCloseTo(16, 1);
    const h3 = await pixels("h3", ["margin-top", "margin-bottom"]);
    expect(h3["margin-top"]).toBeCloseTo(32, 1);
    expect(h3["margin-bottom"]).toBeCloseTo(16, 1);
    const h4 = await pixels("h4", ["margin-top", "margin-bottom"]);
    expect(h4["margin-top"]).toBeCloseTo(16, 1);
    expect(h4["margin-bottom"]).toBeCloseTo(16, 1);
    const ul = await pixels("ul", ["margin-top", "margin-bottom", "padding-left"]);
    expect(ul["margin-top"]).toBeCloseTo(16, 1);
    expect(ul["margin-bottom"]).toBeCloseTo(16, 1);
    expect(ul["padding-left"]).toBeCloseTo(18, 1);
    const secondLi = await body
      .locator("ul > li")
      .nth(1)
      .evaluate((element) => parseFloat(getComputedStyle(element).marginTop));
    expect(secondLi).toBeCloseTo(6, 1);
    const quote = await pixels("blockquote", [
      "margin-top",
      "border-left-width",
      "padding-left",
    ]);
    expect(quote["margin-top"]).toBeCloseTo(16, 1);
    expect(quote["border-left-width"]).toBeCloseTo(2, 1);
    expect(quote["padding-left"]).toBeCloseTo(14, 1);
    const hr = await pixels("hr", ["margin-top", "margin-bottom", "height", "border-top-width"]);
    expect(hr["margin-top"]).toBeCloseTo(32, 1);
    expect(hr["margin-bottom"]).toBeCloseTo(32, 1);
    expect(hr["height"]).toBeGreaterThan(0);
    expect(hr["height"]).toBeLessThanOrEqual(1);
    expect(hr["border-top-width"]).toBeCloseTo(0, 1);
    const inlineCode = await pixels("code", [
      "border-top-width",
      "padding-left",
      "border-top-left-radius",
    ]);
    // Chromium 在 DPR 1 下把 0.5px 边框解析为 1px；精确 token 由组件测试钉住。
    expect(inlineCode["border-top-width"]).toBeGreaterThan(0);
    expect(inlineCode["border-top-width"]).toBeLessThanOrEqual(1);
    expect(inlineCode["padding-left"]).toBeCloseTo(5, 1);
    expect(inlineCode["border-top-left-radius"]).toBeCloseTo(4, 1);
    // 行内代码必须等宽：`--font-mono` 缺定义时整条 font-family 失效，会掉回正文的 sans。
    const codeFont = await body
      .locator("code")
      .first()
      .evaluate((element) => {
        const computed = getComputedStyle(element);
        return { family: computed.fontFamily, size: computed.fontSize };
      });
    expect(codeFont.family).toContain("monospace");
    expect(codeFont.family).not.toContain("-apple-system");
    expect(codeFont.size).toBe("12px");

    const link = body.locator("a");
    const resting = await style("a", ["text-decoration-line"]);
    expect(resting["text-decoration-line"]).toBe("none");
    await link.hover();
    const hovered = await style("a", [
      "text-decoration-line",
      "text-decoration-style",
      "text-underline-offset",
    ]);
    expect(hovered["text-decoration-line"]).toContain("underline");
    expect(hovered["text-decoration-style"]).toBe("dotted");
    expect(parseFloat(hovered["text-underline-offset"])).toBeCloseTo(3, 1);
    await page.mouse.move(0, 0);

    // 用户消息气泡：带底色、20px 圆角、8px 12px 内距、无描边；助手正文无底无框无圆角。
    const user = page.locator('[data-testid="message-row"][data-role="user"] .bubble').last();
    const assistant = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
    const userBox = await user.evaluate((element) => {
      const computed = getComputedStyle(element);
      return {
        background: computed.backgroundColor,
        radius: parseFloat(computed.borderTopLeftRadius),
        paddingTop: parseFloat(computed.paddingTop),
        paddingLeft: parseFloat(computed.paddingLeft),
        borderTop: parseFloat(computed.borderTopWidth),
        borderLeft: parseFloat(computed.borderLeftWidth),
      };
    });
    const bubble = await page.evaluate(() => {
      const raw = getComputedStyle(document.documentElement).getPropertyValue("--bubble").trim();
      const [r, g, b] = raw.split(/\s+/).map(Number);
      return `rgb(${r}, ${g}, ${b})`;
    });
    expect(userBox.background).toBe(bubble);
    expect(userBox.radius).toBeCloseTo(20, 1);
    expect(userBox.paddingTop).toBeCloseTo(8, 1);
    expect(userBox.paddingLeft).toBeCloseTo(12, 1);
    expect(userBox.borderTop).toBeCloseTo(0, 1);
    expect(userBox.borderLeft).toBeCloseTo(0, 1);
    const assistantBox = await assistant.evaluate((element) => {
      const computed = getComputedStyle(element);
      return {
        background: computed.backgroundColor,
        radius: parseFloat(computed.borderTopLeftRadius),
        borderTop: parseFloat(computed.borderTopWidth),
      };
    });
    expect(assistantBox.background).toBe("rgba(0, 0, 0, 0)");
    expect(assistantBox.radius).toBeCloseTo(0, 1);
    expect(assistantBox.borderTop).toBeCloseTo(0, 1);
  } finally {
    await mutating(request, "delete", `/api/sessions/${id}`).catch(() => undefined);
  }
});

test("代码块与图标按钮：语言标签、横向滚动、复制回显、可访问名", async ({ page, request }) => {
  await runTurn(request);
  await open(page);

  await expect(page.getByTestId("code-lang").last()).toHaveText("ts");
  const body = page.getByTestId("code-body").last();
  // 服务端先到 idle，浏览器侧 transcript 还在逐条应用事件：等最后一行落地、轮次退出运行态，
  // 再从实时 DOM 取最后一个围栏量尺寸，避免量到流式中被替换掉的旧节点。
  await expect(body).toContainText("const second = 2;");
  await page
    .waitForFunction(
      () =>
        document.querySelector("[data-testid=session-header-status]")?.getAttribute("data-tone") !==
        "running",
      null,
      { timeout: 15_000 },
    )
    .catch(() => undefined);
  await page.waitForTimeout(300);
  const overflow = await page.evaluate(() => {
    const nodes = document.querySelectorAll('[data-testid="code-body"]');
    const element = nodes[nodes.length - 1];
    return {
      scrollWidth: element.scrollWidth,
      clientWidth: element.clientWidth,
      whiteSpace: getComputedStyle(element).whiteSpace,
    };
  });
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

  // 减少动效：.copy-feedback 的动画只是「1s 后复位」的计时器（keyframes 两端 opacity 0），
  // 不是位移；把它压到 0.01ms 会让回显瞬间消失，等于对这类用户去掉复制反馈。
  await page.emulateMedia({ reducedMotion: "reduce" });
  await copy.click();
  await expect(copy).toHaveAttribute("aria-label", "已复制");
  await page.waitForTimeout(300);
  await expect(copy).toHaveAttribute("aria-label", "已复制");
  const reduced = await feedback.evaluate((element) => {
    const computed = getComputedStyle(element);
    return {
      animationName: computed.animationName,
      animationDuration: computed.animationDuration,
      transform: computed.transform,
    };
  });
  expect(reduced.animationName).toBe("copy-feedback");
  expect(reduced.animationDuration).toBe("1s");
  expect(reduced.transform).toBe("none");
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
