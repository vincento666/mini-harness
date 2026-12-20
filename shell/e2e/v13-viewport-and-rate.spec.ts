import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { revealAll } from "./reveal";
import { ensureDir, shot } from "./evidence";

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
    await shot(page, OUT, `${name}-${width}.png`);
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
  ensureDir(OUT);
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
  await expect(page.getByTestId("turn-group").last()).toHaveAttribute("data-running", "true", {
    timeout: 30_000,
  });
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

test("新消息置顶时上边距与首条消息对齐", async ({ page, request }) => {
  test.setTimeout(60_000);
  const sessionId = await seed(request, "e2e/fixtures/two-turns.json");
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  const input = page.getByTestId("composer-input");
  await expect(input).toBeEnabled();
  await input.fill("第一句");
  await input.press("Enter");
  await expect(page.getByTestId("message-row").filter({ hasText: "第一答" })).toHaveCount(1, {
    timeout: 20_000,
  });
  // 等第一轮真正收尾：状态与标题渲染无关，间距判据不依赖另一处修复。
  await expect
    .poll(
      async () => {
        const response = await request.get("/api/sessions", { headers: HEADERS });
        const body = (await response.json()) as {
          sessions: Array<{ session_id: string; status: string }>;
        };
        return body.sessions.find((item) => item.session_id === sessionId)?.status ?? "missing";
      },
      { timeout: 20_000 },
    )
    .toBe("idle");

  /** 首条消息距内容原点的间距，与最后一条用户消息距视口上缘的间距。 */
  const gaps = () =>
    page.getByTestId("canvas-scroll").evaluate((element) => {
      const containerTop = element.getBoundingClientRect().top;
      const messages = element.querySelector<HTMLElement>(".messages");
      const users = element.querySelectorAll<HTMLElement>(
        '[data-testid="message-row"][data-role="user"]',
      );
      const last = users[users.length - 1];
      return {
        firstInset:
          messages === null
            ? Number.NaN
            : Math.round(messages.getBoundingClientRect().top - containerTop + element.scrollTop),
        pinnedGap:
          last === undefined
            ? Number.NaN
            : Math.round(last.getBoundingClientRect().top - containerTop),
      };
    });

  await input.fill("第二句");
  await input.press("Enter");
  await expect
    .poll(
      async () => {
        const value = await gaps();
        return Math.abs(value.pinnedGap - value.firstInset);
      },
      { timeout: 10_000 },
    )
    .toBeLessThanOrEqual(1);

  // 钉值：首条消息距内容原点 10px（`.canvas-badges` 上内距），置顶消息保持同一间距。
  const anchored = await gaps();
  expect(anchored.firstInset).toBe(10);
  expect(anchored.pinnedGap).toBe(anchored.firstInset);
});

test("画布不再挂按轮统计/速率，底部只留整段会话均值", async ({ page }) => {
  test.setTimeout(60_000);
  ensureDir(OUT);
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

  // 两轮都是纯正文：不画可折叠的过程行，但每轮仍留一行静态「已完成」标题。
  await expect(page.getByTestId("message-row")).toHaveCount(2, { timeout: 20_000 });
  await expect(page.getByTestId("turn-group")).toHaveCount(2);
  await expect(page.getByTestId("turn-block")).toHaveCount(2);
  await expect(page.locator('[data-testid="turn-group"][data-static="true"]')).toHaveCount(2);

  // 已删除的交互总标题一族节点全部不在（速率、用时、统计都不再画在轮上）。
  for (const id of [
    "interaction-group",
    "interaction-title",
    "interaction-elapsed",
    "interaction-rate",
    "interaction-metrics",
    "interaction-sep",
    "turn-group-meta",
    "turn-elapsed",
  ]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }
  // 推送面只剩底部那一条会话均值：画布上没有按轮速率；「用时」只进轮标题。
  await expect(page.getByTestId("usage-tpot")).toHaveText("TPOT 3 tok/s");
  await expect(page.getByText(/token\/s/)).toHaveCount(0);
  await expect(page.getByText(/用时/)).toHaveCount(2);

  for (const width of [1440, 720]) {
    await page.setViewportSize({ width, height: 900 });
    await shot(page, OUT, `rate-scope-${width}.png`);
  }
});
