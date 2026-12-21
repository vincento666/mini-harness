import { expect, test, type APIRequestContext } from "@playwright/test";

import { expandInteractions, expandSteps } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  fixture: string,
  extra: Record<string, string> = {},
): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  const { mkdirSync } = await import("node:fs");
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, ...extra },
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

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request
      .delete(`/api/sessions/${sessionId}`, { headers: HEADERS })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});

test("流式定稿、思考折叠与轮摘要展开", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-stream", "e2e/fixtures/s1-stream.json");
  await runTurn(request, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await expect(page.getByTestId("message-row").last()).toContainText("第二段也在这里");
  await expandInteractions(page);

  // 轮结束后过程默认折叠：轮尾父行在，思考行不在。
  const summary = page.getByTestId("turn-group");
  await expect(page.getByTestId("turn-group-title")).toContainText("已完成分析");
  await expect(summary.locator("button[aria-expanded]")).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);

  await summary.locator("button[aria-expanded]").click();
  await expandSteps(page);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(1);
  await expect(page.getByTestId("reasoning-row")).toContainText("先确认用户想要流式");

  // 刷新后正文一致，过程重新默认折叠。
  await page.reload();
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("message-row").last()).toContainText("第二段也在这里");
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
});

test("前台发消息：流式定稿不重复、轮尾父行换成聚合标题", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-live", "e2e/fixtures/s1-stream.json");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("composer-input").fill("开始");
  await page.getByTestId("composer-send").click();

  await expect(page.getByTestId("message-row").last()).toContainText("第二段也在这里", {
    timeout: 15_000,
  });
  await expect(page.getByTestId("composer-status")).toHaveCount(0);
  await expandInteractions(page);
  await expect(page.getByTestId("turn-group")).toHaveAttribute("data-running", "false");
  await expect(page.getByTestId("pending-message")).toHaveCount(0);
  const bodies = await page
    .getByTestId("message-row")
    .filter({ hasText: "第二段也在这里" })
    .count();
  expect(bodies).toBe(1);
});

test("写文件触发审批，批准后工具卡成功", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-tools", "e2e/fixtures/s1-tools.json");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("composer-input").fill("写一个文件");
  await page.getByTestId("composer-send").click();

  const bar = page.getByTestId("approval-bar");
  await expect(bar).toBeVisible();
  await expect(bar).toContainText("write");
  await expect(bar).toContainText("s1-approved.txt");
  await page.getByTestId("approval-approve").click();
  // 点一次就收起接管条：不必等 approval/response 落盘，也不给人点第二次的机会。
  await expect(page.getByTestId("approval-bar")).toHaveCount(0);

  await expect(page.getByTestId("message-row").last()).toContainText("S1 审批链路通过");
  await expandInteractions(page);
  await expect(page.getByTestId("turn-group-meta")).toContainText("已编辑 1 个文件");
  await page.getByTestId("turn-group").locator("button[aria-expanded]").click();
  await expandSteps(page);

  const tool = page.getByTestId("tool-row").filter({ hasText: "write" }).last();
  await expect(tool).toHaveAttribute("data-status", "ok");
  // 参数留在工具行自己的展开体里，折叠时标题只有「结束态标签 · 工具名」。
  await tool.locator("button[aria-expanded]").click();
  await expect(tool).toContainText("s1-approved.txt");
});

test("拒绝审批后工具失败但轮继续", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-deny", "e2e/fixtures/s1-tools.json");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("composer-input").fill("写一个文件");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("approval-bar")).toBeVisible();
  await page.getByTestId("approval-deny").click();

  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 20_000 });
  await expandInteractions(page);
  const summary = page.getByTestId("turn-group");
  await expect(summary).toBeVisible({ timeout: 15_000 });
  await summary.locator("button[aria-expanded]").click();
  await expandSteps(page);
  await expect(
    page.getByTestId("tool-row").filter({ hasText: "write" }).last(),
  ).toHaveAttribute("data-status", "failed");
});

test("失败工具卡不被折叠隐藏", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-failure", "e2e/fixtures/s1-failure.json");
  await runTurn(request, sessionId);
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await expect(page.getByTestId("message-row").last()).toContainText("S1 仍把失败当作结果展示");
  await expandInteractions(page);
  await page.getByTestId("turn-group").locator("button[aria-expanded]").click();
  await expandSteps(page);
  const tool = page.getByTestId("tool-row").filter({ hasText: "read" }).last();
  await expect(tool).toHaveAttribute("data-status", "failed");
  await tool.locator("button[aria-expanded]").click();
  await expect(tool).toContainText("definitely-missing.txt");
});

test("问答接管后用选项回答", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-question", "e2e/fixtures/s1-question.json");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("composer-input").fill("问我一个问题");
  await page.getByTestId("composer-send").click();
  const bar = page.getByTestId("question-bar");
  await expect(bar).toBeVisible();
  await expect(bar).toContainText("选 A 还是 B");

  await page.setViewportSize({ width: 375, height: 812 });
  expect(await bar.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(1);
  for (const id of ["question-input", "question-submit"]) {
    const box = await page.getByTestId(id).boundingBox();
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(24);
    expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual(375.5);
  }

  await page.getByText("A", { exact: true }).click();

  await expect(page.getByTestId("message-row").last()).toContainText("你选了 A");
  await expect(page.getByTestId("question-bar")).toHaveCount(0);
});

test("停止正在跑的轮", async ({ page, request }) => {
  // 自动批准，避开审批接管条占住 composer 的窗口，直接验证运行中的停止按钮。
  const sessionId = await seed(request, "ws-s1-cancel", "e2e/fixtures/s1-cancel-long.json", {
    approval: "auto",
  });
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("composer-input").fill("跑一个长命令");
  await page.getByTestId("composer-send").click();

  const stop = page.getByTestId("composer-stop");
  await expect(stop).toBeVisible({ timeout: 10_000 });
  await expect(stop).toHaveAttribute("aria-label", "停止");
  // 取消是瞬时状态：mock 轮在忙碌窗口内就会收尾，逐帧断言会漏。用 MutationObserver
  // 记录按钮是否曾进入「正在取消 / aria-busy=true」，收尾后再校验。
  await page.evaluate(() => {
    const target = document.querySelector('[data-testid="composer-stop"]');
    const flag = window as unknown as { __stopBusy?: boolean; __stopLabel?: string };
    flag.__stopBusy = false;
    flag.__stopLabel = target?.getAttribute("aria-label") ?? "";
    if (target === null) return;
    const observer = new MutationObserver(() => {
      if (target.getAttribute("aria-busy") === "true") flag.__stopBusy = true;
      if (target.getAttribute("aria-label") === "正在取消") flag.__stopLabel = "正在取消";
      if (!target.isConnected) observer.disconnect();
    });
    observer.observe(target, { attributes: true, attributeFilter: ["aria-busy", "aria-label"] });
  });
  await stop.click();
  await expect
    .poll(() =>
      page.evaluate(
        () => (window as unknown as { __stopLabel?: string }).__stopLabel === "正在取消",
      ),
    )
    .toBe(true);
  await expect
    .poll(() =>
      page.evaluate(
        () => (window as unknown as { __stopBusy?: boolean }).__stopBusy === true,
      ),
    )
    .toBe(true);
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 20_000 });
  await expandInteractions(page);
  // 取消收尾后轮父行退出运行态，不能挂着「正在等待模型响应」。
  await expect(page.getByTestId("turn-group")).toHaveAttribute("data-running", "false");
  await expect(page.getByTestId("composer-status")).toHaveCount(0);

  await page.getByTestId("turn-group").locator("button[aria-expanded]").click();
  await expandSteps(page);
  await expect(page.getByTestId("tool-row").last()).toHaveAttribute("data-status", "cancelled");
});

test("队列满保留草稿", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-busy", "e2e/fixtures/s1-cancel-long.json", {
    approval: "auto",
  });
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("composer-input").fill("跑一个长命令");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("composer-stop")).toBeVisible({ timeout: 10_000 });

  await page.getByTestId("composer-input").fill("排队一");
  await page.getByTestId("composer-input").press("Enter");
  await expect(page.getByTestId("pending-message").filter({ hasText: "排队一" })).toBeVisible({
    timeout: 5_000,
  });

  await page.getByTestId("composer-input").fill("排队二");
  await page.getByTestId("composer-input").press("Enter");
  await expect(page.getByTestId("composer-error")).toContainText("上一条还在跑");
  await expect(page.getByTestId("composer-input")).toHaveValue("排队二");

  await page.getByTestId("composer-stop").click().catch(() => undefined);
  // 排队消息会在取消后接着跑；等会话真的空闲，afterEach 才能删掉它，不占宿主名额。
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
});

test("斜杠面板选中命令后走 /commands 并显示输出", async ({ page, request }) => {
  const sessionId = await seed(request, "ws-s1-command", "e2e/fixtures/turns.json");
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  const requests: string[] = [];
  page.on("request", (sent) => {
    if (sent.method() === "POST") requests.push(new URL(sent.url()).pathname);
  });

  await page.getByTestId("composer-input").fill("/");
  await expect(page.getByTestId("slash-panel")).toBeVisible();
  await page.getByTestId("slash-command").first().click();
  await expect(page.getByTestId("composer-input")).toHaveValue(/^\/\S+ $/);
  await page.getByTestId("composer-input").press("Enter");

  await expect(page.getByTestId("command-result")).toBeVisible({ timeout: 15_000 });
  expect(requests).toContain(`/api/sessions/${sessionId}/commands`);
  expect(requests).not.toContain(`/api/sessions/${sessionId}/messages`);
});
