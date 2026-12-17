import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const STUB_URL = "http://127.0.0.1:19431/paced/v1";
const OUT = "../docs/verification/interaction-summary-collapse";
/** 两步生成时长不同（20 tok/2s 与 10 tok/10s），三个口径的值互不相同。 */
const RATE_SESSION = "aaaabbbbccccddddeeeeffff00001111";
const HISTORY_TURNS = Number(process.env.E2E_HISTORY_TURNS ?? 8);

const SETTINGS = {
  profiles: [
    {
      name: "长流桩",
      provider: "openai",
      model: "stub-model",
      base_url: STUB_URL,
      api_key_env: "MINIHNS_E2E_KEY",
      proxy: "",
      window: 64000,
      reserve: 2048,
    },
  ],
  defaults: { preset: "standard" },
  display: { theme: "system", showCodes: false },
  notifications: { enabled: false },
};

const active = new Set<string>();

/** 历史轮：有足够高度，才能验证新消息被顶到视口上缘而不是贴底。 */
function writeHistoryFixture(): string {
  const path = `${process.cwd()}/.e2e/v13-history.json`;
  const entries = Array.from({ length: HISTORY_TURNS }, (_, index) => ({
    content: `第 ${index + 1} 轮：先读笔记，再核对上下文，最后给出可以复用的摘要。`,
    deltas: [`第 ${index + 1} 轮`, "：先读笔记，再核对上下文，最后给出可以复用的摘要。"],
    finish_reason: "stop",
  }));
  writeFileSync(path, `${JSON.stringify(entries, null, 2)}\n`);
  return path;
}

async function seed(api: APIRequestContext, fixture: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/ws-v13`;
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function fillHistory(api: APIRequestContext, sessionId: string): Promise<void> {
  for (let index = 1; index <= HISTORY_TURNS; index += 1) {
    const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
      headers: HEADERS,
      data: { content: `准备 ${index}` },
    });
    expect(sent.status()).toBe(202);
    await expect
      .poll(
        async () => {
          const response = await api.get("/api/sessions", { headers: HEADERS });
          const body = (await response.json()) as {
            sessions: Array<{ session_id: string; status: string; turns: number }>;
          };
          const entry = body.sessions.find((item) => item.session_id === sessionId);
          if (entry === undefined) return "missing";
          return entry.status === "idle" && entry.turns >= index ? "settled" : entry.status;
        },
        { timeout: 60_000 },
      )
      .toBe("settled");
  }
}

async function openPaced(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
  await page.getByTestId("model-select").click();
  await page.getByTestId("model-option").filter({ hasText: "长流桩" }).click();
}

async function shoot(page: Page, name: string): Promise<void> {
  for (const width of [1440, 720]) {
    await page.setViewportSize({ width, height: 900 });
    // 等下一片正文到达：换宽度后锚点按新视口重算一次。
    await page.waitForTimeout(400);
    await page.screenshot({ path: `${OUT}/${name}-${width}.png` });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
}

interface Anchor {
  top: number;
  scrollTop: number;
  max: number;
  viewport: number;
  followers: number;
}

async function anchorOf(page: Page): Promise<Anchor> {
  return page.getByTestId("canvas-scroll").evaluate((element): Anchor => {
    const rows = element.querySelectorAll<HTMLElement>(
      '[data-testid="pending-message"], [data-testid="message-row"][data-role="user"]',
    );
    const target = rows[rows.length - 1];
    return {
      top:
        target === undefined
          ? Number.NaN
          : Math.round(target.getBoundingClientRect().top - element.getBoundingClientRect().top),
      scrollTop: Math.round(element.scrollTop),
      max: Math.round(element.scrollHeight - element.clientHeight),
      viewport: element.clientHeight,
      followers: document.querySelectorAll('[data-testid="back-to-bottom"]').length,
    };
  });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, JSON.stringify(SETTINGS)] as const,
  );
  await page.setViewportSize({ width: 1440, height: 900 });
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("新消息停在视口顶部、流式不抢滚动，用户上翻仍能回看历史", async ({ page, request }) => {
  test.setTimeout(180_000);
  mkdirSync(OUT, { recursive: true });
  const sessionId = await seed(request, writeHistoryFixture());
  await fillHistory(request, sessionId);

  await openPaced(page, sessionId);
  const canvas = page.getByTestId("canvas-scroll");
  // 打开历史会话时先跟随到底：等回放落定再发消息，锚点量的才是稳定布局。
  await expect
    .poll(async () => {
      const anchor = await anchorOf(page);
      return anchor.max - anchor.scrollTop;
    })
    .toBeLessThanOrEqual(2);

  await page.getByTestId("composer-input").fill("长任务：跑个慢命令，再把结论整段写出来");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("interaction-group").last()).toHaveAttribute(
    "data-state",
    "running",
    { timeout: 30_000 },
  );
  await page.waitForTimeout(500);

  const anchored = await anchorOf(page);
  // 新消息顶到视口上缘，下方由尾垫留出增长空间。
  expect(anchored.top).toBeGreaterThanOrEqual(-2);
  expect(anchored.top).toBeLessThanOrEqual(16);
  const tail = await page
    .getByTestId("canvas-tail")
    .evaluate((element) => Math.round((element as HTMLElement).getBoundingClientRect().height));
  expect(tail).toBeGreaterThan(40);

  // 流式期间视口不动：采样跨过思考、长任务与正文开头。
  const samples: number[] = [];
  for (let index = 0; index < 20; index += 1) {
    samples.push((await anchorOf(page)).scrollTop);
    await page.waitForTimeout(250);
  }
  expect(Math.max(...samples) - Math.min(...samples)).toBeLessThanOrEqual(12);
  await shoot(page, "viewport-anchored");

  // 用户上翻：之后的新增内容不得把视口拽回去。
  await canvas.evaluate((element) => {
    element.scrollTop -= 200;
  });
  const manual = (await anchorOf(page)).scrollTop;
  await page.waitForTimeout(1_500);
  const afterScroll = await anchorOf(page);
  expect(manual).toBeLessThanOrEqual(anchored.scrollTop - 150);
  expect(Math.abs(afterScroll.scrollTop - manual)).toBeLessThanOrEqual(4);
  expect(afterScroll.followers).toBeGreaterThan(0);
});

test("总标题行带统计/箭头/本轮速率，底部是整段会话均值", async ({ page }) => {
  test.setTimeout(60_000);
  mkdirSync(OUT, { recursive: true });
  // 静态夹具工作区不存在：固定自动恢复失败并回退历史，避免真实 /resume 占宿主限流额度。
  await page.route(`**/api/sessions/${RATE_SESSION}/resume`, async (route) => {
    await route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "WORKSPACE_MISSING", detail: "恢复的工作区不存在" },
      }),
    });
  });
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${RATE_SESSION}`).click();

  const groups = page.getByTestId("interaction-group");
  await expect(groups).toHaveCount(2, { timeout: 20_000 });
  const first = groups.first();
  const second = groups.nth(1);
  // 收起态：标题 + 工具/文件统计 + 本轮速率 + 箭头，全在同一行。
  await expect(first.getByTestId("interaction-title")).toHaveText(/^已完成，用时/);
  await expect(first.getByTestId("interaction-metric-toolCalls")).toHaveText("0 次工具调用");
  await expect(first.getByTestId("interaction-metric-files")).toHaveText("0 个文件");
  await expect(first.getByTestId("interaction-rate")).toHaveText("10 token/s");
  await expect(second.getByTestId("interaction-rate")).toHaveText("1 token/s");
  // 底部是整段会话的总平均：30 tok ÷ 12s = 2.5 → 3 tok/s，与按轮的两个值都不同。
  await expect(page.getByTestId("usage-rate")).toHaveText("会话均值 3 tok/s");

  const geometry = await first.evaluate((element) => {
    const head = element.querySelector<HTMLElement>(".interaction-head");
    const title = element.querySelector<HTMLElement>('[data-testid="interaction-title"]');
    const sep = element.querySelector<HTMLElement>('[data-testid="interaction-sep"]');
    const metrics = element.querySelector<HTMLElement>('[data-testid="interaction-metrics"]');
    const rate = element.querySelector<HTMLElement>('[data-testid="interaction-rate"]');
    const chevron = element.querySelector<HTMLElement>(".turn-chev");
    const edge = (node: HTMLElement | null, side: "left" | "right"): number =>
      node === null ? -1 : Math.round(node.getBoundingClientRect()[side]);
    return {
      headHeight: head === null ? 0 : Math.round(head.getBoundingClientRect().height),
      titleRight: edge(title, "right"),
      sepLeft: edge(sep, "left"),
      metricsLeft: edge(metrics, "left"),
      metricsRight: edge(metrics, "right"),
      chevronLeft: edge(chevron, "left"),
      rateLeft: edge(rate, "left"),
      rateRight: edge(rate, "right"),
      headRight: head === null ? 0 : Math.round(head.getBoundingClientRect().right),
    };
  });
  // 一行放得下：行高 32；统计块用竖线与标题隔开并紧跟其后，箭头收在统计块末尾，
  // 最右是回合平均速率。
  expect(geometry.headHeight).toBe(32);
  expect(geometry.sepLeft).toBeGreaterThanOrEqual(geometry.titleRight);
  expect(geometry.metricsLeft).toBeGreaterThan(geometry.sepLeft);
  expect(geometry.chevronLeft).toBeGreaterThan(geometry.metricsRight);
  expect(geometry.rateLeft).toBeGreaterThan(geometry.chevronLeft);
  expect(geometry.headRight - geometry.rateRight).toBeLessThanOrEqual(16);

  for (const width of [1440, 720]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({ path: `${OUT}/rate-scope-${width}.png` });
  }
});
