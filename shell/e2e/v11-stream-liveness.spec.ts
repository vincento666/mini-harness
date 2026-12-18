import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { revealAll } from "./reveal";
import { ensureDir, saveJson, shot } from "./evidence";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const STUB_URL = "http://127.0.0.1:19431/paced/v1";
const OUT = "../docs/verification/interaction-summary-collapse";

/** 长流桩：每次调用先 40 片思考（20ms/片），再 `bash sleep 6`，然后 400 片正文（20ms/片）。 */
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
/** 历史轮数：默认 10 轮，调大用来找「长会话 + 长流式」的卡顿拐点。 */
const HISTORY_TURNS = Number(process.env.E2E_HISTORY_TURNS ?? 10);

/** 历史轮：长会话的画布派生成本才是真实量级（与 v9 同一手法）。 */
function writeHistoryFixture(): string {
  const path = `${process.cwd()}/.e2e/v11-history.json`;
  const entries = Array.from({ length: HISTORY_TURNS }, (_, index) => ({
    content: `第 ${index + 1} 轮准备的结论：先读一下笔记，再核对上下文，最后给出可以复用的摘要。`,
    deltas: [`第 ${index + 1} 轮准备`, "的结论：先读一下笔记，再核对上下文，最后给出可以复用的摘要。"],
    finish_reason: "stop",
  }));
  writeFileSync(path, `${JSON.stringify(entries, null, 2)}\n`);
  return path;
}

/** 空历史的小 fixture：rAF 停摆用例只关心流式落盘节奏，不背长会话的画布成本。 */
function writeSingleFixture(): string {
  const path = `${process.cwd()}/.e2e/v11-single.json`;
  writeFileSync(
    path,
    `${JSON.stringify(
      [{ content: "先跑个长命令。", deltas: ["先跑个长命令。"], finish_reason: "stop" }],
      null,
      2,
    )}\n`,
  );
  return path;
}

async function seed(api: APIRequestContext, fixture: string): Promise<string> {  const workspace = `${process.cwd()}/.e2e/ws-stream-liveness`;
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

/** 先用 mock 攒 10 轮历史（走宿主 API，不在 UI 上抢 composer 的忙闲态）。 */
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

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
  await page.getByTestId("model-select").click();
  await page.getByTestId("model-option").filter({ hasText: "长流桩" }).click();
}

interface Probe {
  frames: number[];
  longTasks: number[];
  clicks: number[];
  start: number;
  paint: number;
  growths: Array<{ t: number; len: number }>;
}

interface Stats {
  samples: number;
  longTasks: number;
  clicks: number;
  scrollMoves: number;
  firstPaintMs: number;
  firstTextMs: number;
  growthSteps: number;
  streamWindowMs: number;
  updatesPerSecond: number;
  totalChars: number;
  maxStallMs: number;
  maxSharePct: number;
  maxGapMs: number;
  p95GapMs: number;
  gapsOver200: number;
  maxLongTaskMs: number;
  maxClickMs: number;
}

function percentile(values: readonly number[], ratio: number): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((left, right) => left - right);
  const index = Math.min(sorted.length - 1, Math.floor(sorted.length * ratio));
  return Math.round((sorted[index] ?? 0) * 10) / 10;
}

function round(value: number): number {
  return Math.round(value * 10) / 10;
}

function statsOf(probe: Probe): Stats {
  const growths = probe.growths;
  const totalChars = growths.length === 0 ? 0 : (growths[growths.length - 1]?.len ?? 0);
  const windowMs =
    growths.length < 2 ? 0 : (growths[growths.length - 1]?.t ?? 0) - (growths[0]?.t ?? 0);
  let maxStall = 0;
  let maxShare = growths.length === 0 ? 0 : (growths[0]?.len ?? 0);
  for (let index = 1; index < growths.length; index += 1) {
    const previous = growths[index - 1] as { t: number; len: number };
    const current = growths[index] as { t: number; len: number };
    maxStall = Math.max(maxStall, current.t - previous.t);
    maxShare = Math.max(maxShare, current.len - previous.len);
  }
  return {
    samples: probe.frames.length,
    longTasks: probe.longTasks.length,
    clicks: probe.clicks.length,
    scrollMoves: 0,
    firstPaintMs: probe.paint === 0 ? -1 : round(probe.paint - probe.start),
    firstTextMs: growths.length === 0 ? -1 : round((growths[0]?.t ?? 0) - probe.start),
    growthSteps: growths.length,
    streamWindowMs: round(windowMs),
    updatesPerSecond: windowMs <= 0 ? 0 : round((growths.length / windowMs) * 1_000),
    totalChars,
    maxStallMs: round(maxStall),
    maxSharePct: totalChars === 0 ? 100 : round((maxShare / totalChars) * 100),
    maxGapMs: round(Math.max(0, ...probe.frames)),
    p95GapMs: percentile(probe.frames, 0.95),
    gapsOver200: probe.frames.filter((gap) => gap > 200).length,
    maxLongTaskMs: round(Math.max(0, ...probe.longTasks)),
    maxClickMs: round(Math.max(0, ...probe.clicks)),
  };
}

/**
 * 页面内探针：rAF 帧间隔、`longtask`、整段输出的可见增长节奏，以及每 120ms
 * 点一次交互总标题量点击延迟。增长节奏按「正文行文本长度变化」记，能直接看出
 * 内容是一段段出现，还是攒到结束一次性落出来。
 */
async function installProbe(page: Page): Promise<void> {
  await page.evaluate(() => {
    const probe = {
      frames: [] as number[],
      longTasks: [] as number[],
      clicks: [] as number[],
      start: 0,
      paint: 0,
      growths: [] as Array<{ t: number; len: number }>,
      timer: 0,
    };
    (window as unknown as { __probe: typeof probe }).__probe = probe;
    let previous = performance.now();
    const loop = (now: number) => {
      probe.frames.push(now - previous);
      previous = now;
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) probe.longTasks.push(entry.duration);
    }).observe({ entryTypes: ["longtask"] });
    const bodyOf = (): Element | null => {
      // 运行中的轮默认折叠：过程内容要么在预览行里，要么在展开后的轮体里。
      const preview = document.querySelectorAll('[data-testid="turn-preview"]');
      const inline = preview[preview.length - 1];
      if (inline !== undefined) return inline;
      const bodies = document.querySelectorAll('[data-testid="turn-block"] [role="region"]');
      return bodies[bodies.length - 1] ?? null;
    };
    const lastAssistantRow = (): Element | null => {
      const rows = document.querySelectorAll('[data-testid="message-row"][data-role="assistant"]');
      return rows[rows.length - 1] ?? null;
    };
    let lastBodyLength = -1;
    let lastTextLength = -1;
    let watchedSeq = "";
    new MutationObserver(() => {
      if (probe.start === 0) return;
      const now = performance.now();
      const container = bodyOf();
      const bodyLength = container === null ? 0 : (container.textContent ?? "").length;
      if (bodyLength !== lastBodyLength) {
        lastBodyLength = bodyLength;
        if (probe.paint === 0 && bodyLength > 0) probe.paint = now;
      }
      const row = lastAssistantRow();
      // 只量本轮新出现的那一行：换行（新 seq）时重置游标，不把上一轮的正文算成一次增量。
      const seq = row?.getAttribute("data-seq") ?? "";
      const textLength = row === null ? 0 : (row.textContent ?? "").length;
      if (seq !== watchedSeq) {
        // 新的一行：只把当前长度当基线，不把上一轮的正文记成一次增量。
        watchedSeq = seq;
        lastTextLength = textLength;
        return;
      }
      if (textLength !== lastTextLength && textLength > 0) {
        lastTextLength = textLength;
        probe.growths.push({ t: now, len: textLength });
      }
    }).observe(document.body, { childList: true, characterData: true, subtree: true });
    probe.timer = window.setInterval(() => {
      // 点思考行的开合：不折叠交互体，正文测量不被挂卸干扰。
      const rows = document.querySelectorAll('[data-testid="reasoning-row"]');
      const row = rows[rows.length - 1];
      const button = row?.querySelector("button[aria-expanded]");
      if (!(button instanceof HTMLElement)) return;
      const before = button.getAttribute("aria-expanded");
      const at = performance.now();
      const observer = new MutationObserver(() => {
        if (button.getAttribute("aria-expanded") === before) return;
        observer.disconnect();
        probe.clicks.push(performance.now() - at);
      });
      observer.observe(button, { attributes: true, attributeFilter: ["aria-expanded"] });
      button.click();
      window.setTimeout(() => observer.disconnect(), 3_000);
    }, 120);
  });
}

async function markStart(page: Page): Promise<void> {
  await page.evaluate(() => {
    (window as unknown as { __probe: { start: number } }).__probe.start = performance.now();
  });
}

async function readProbe(page: Page): Promise<Probe> {
  return page.evaluate(() => {
    const probe = (window as unknown as { __probe: Probe & { timer: number } }).__probe;
    window.clearInterval(probe.timer);
    return {
      frames: probe.frames,
      longTasks: probe.longTasks,
      clicks: probe.clicks,
      start: probe.start,
      paint: probe.paint,
      growths: probe.growths,
    };
  });
}

/** 只读不清探针：rAF 停摆用例要在中途取样，不能把计时器停掉。 */
async function peekProbe(page: Page): Promise<Probe> {
  return page.evaluate(() => {
    const probe = (window as unknown as { __probe: Probe }).__probe;
    return {
      frames: [...probe.frames],
      longTasks: [...probe.longTasks],
      clicks: [...probe.clicks],
      start: probe.start,
      paint: probe.paint,
      growths: [...probe.growths],
    };
  });
}

/** 模拟「窗口被遮挡 / 标签页在后台」：rAF 不回调，只把回调记账，等 `__releaseRaf`。 */
async function suspendRaf(page: Page): Promise<void> {
  await page.evaluate(() => {
    const original = window.requestAnimationFrame.bind(window);
    const held: FrameRequestCallback[] = [];
    (window as unknown as { __releaseRaf: () => void }).__releaseRaf = () => {
      window.requestAnimationFrame = original;
      for (const callback of held) original(callback);
      held.length = 0;
    };
    window.requestAnimationFrame = (callback: FrameRequestCallback) => {
      held.push(callback);
      return 0;
    };
  });
}

async function releaseRaf(page: Page): Promise<void> {
  await page.evaluate(() => {
    (window as unknown as { __releaseRaf: () => void }).__releaseRaf();
  });
}

async function assistantLength(page: Page): Promise<number> {
  return page.evaluate(() => {
    const rows = document.querySelectorAll('[data-testid="message-row"][data-role="assistant"]');
    const row = rows[rows.length - 1];
    return row instanceof Element ? (row.textContent ?? "").length : 0;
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

test("长任务 + 长流式正文：内容增量出现且执行中仍可点开合（issue #9）", async ({ page, request }) => {
  test.setTimeout(180_000);
  ensureDir(OUT);
  const fixture = writeHistoryFixture();
  const sessionId = await seed(request, fixture);
  await fillHistory(request, sessionId);

  await open(page, sessionId);
  await installProbe(page);
  const input = page.getByTestId("composer-input");
  await input.fill("长任务：跑个慢命令，再把结论整段写出来");
  await markStart(page);
  await input.press("Enter");
  await expect(input).toHaveValue("", { timeout: 15_000 });

  const running = page.getByTestId("turn-group").last();
  await expect(running).toHaveAttribute("data-running", "true", { timeout: 30_000 });
  // 折叠态不渲染正文；探针要量可见增长，先展开本轮。
  await running.getByTestId("turn-title-button").click();
  await expect(running).toHaveAttribute("data-open", "true");
  // 长任务窗口里工具行必须在场（展开后落在轮体里）。
  await expect(page.getByTestId("tool-row")).toHaveCount(1, { timeout: 30_000 });
  // 先把数值落到 stats 再断言：卡死/断流时也要留下这一次的原始证据。
  await expect(running)
    .toHaveAttribute("data-running", "false", { timeout: 150_000 })
    .catch(() => undefined);
  const stats = statsOf(await readProbe(page));
  saveJson(OUT, `issue-9-longtask-metrics.json`, stats);
  console.log("issue-9 longtask metrics", JSON.stringify(stats));

  await expect(running).toHaveAttribute("data-running", "false", { timeout: 10_000 });
  // 400 片正文必须全部落到画布上：断流或丢帧时这里先红。
  await expect(page.locator('[data-testid="message-row"][data-role="assistant"]').last()).toContainText(
    "第 400 句流式正文",
    { timeout: 10_000 },
  );
  await expect(page.getByTestId("stream-end")).toHaveCount(0);

  // 首字：思考在第一次模型调用后就要出现，不能等整轮结束。
  expect(stats.firstPaintMs).toBeGreaterThan(0);
  expect(stats.firstPaintMs).toBeLessThan(3_000);
  // 增量出现：正文不是攒到结束一次性落盘。
  expect(stats.firstTextMs).toBeGreaterThan(0);
  expect(stats.growthSteps).toBeGreaterThanOrEqual(20);
  expect(stats.maxStallMs).toBeLessThan(1_000);
  expect(stats.maxSharePct).toBeLessThan(60);
  // 主线程：帧间隔与长任务都压在 250ms 以内，执行中点击有响应。
  expect(stats.maxGapMs).toBeLessThan(250);
  expect(stats.gapsOver200).toBeLessThanOrEqual(2);
  expect(stats.maxLongTaskMs).toBeLessThan(250);
  expect(stats.clicks).toBeGreaterThanOrEqual(3);
  expect(stats.maxClickMs).toBeLessThan(1_000);
});

/**
 * issue #9 的第二个失败面：窗口被遮挡 / 标签页在后台时 `requestAnimationFrame`
 * 不回调。合批只挂在 rAF 上时，流式 chunk 会一路攒到 rAF 恢复（或整轮结束）才落一次，
 * 用户看到的就是「卡住然后突然整段输出」。这里把 rAF 换成只记账的空实现来复现。
 */
test("rAF 不回调时流式正文仍按时间上界落盘（issue #9）", async ({ page, request }) => {
  test.setTimeout(180_000);
  const sessionId = await seed(request, writeSingleFixture());

  await open(page, sessionId);
  await installProbe(page);
  await suspendRaf(page);
  const input = page.getByTestId("composer-input");
  await input.fill("长任务：跑个慢命令，再把结论整段写出来");
  await markStart(page);
  await input.press("Enter");
  await expect(input).toHaveValue("", { timeout: 15_000 });

  const running = page.getByTestId("turn-group").last();
  await expect(running).toHaveAttribute("data-running", "true", { timeout: 30_000 });
  // 折叠态不渲染正文；探针按可见正文增长记账，先展开本轮。
  await running.getByTestId("turn-title-button").click();
  await expect(running).toHaveAttribute("data-open", "true");
  // 正文开始前有 40 片思考 + `sleep 6`；rAF 停摆期间正文也必须照常往上长。
  await expect
    .poll(async () => assistantLength(page), { timeout: 30_000, intervals: [200] })
    .toBeGreaterThan(0);
  const before = (await peekProbe(page)).growths.length;
  await page.waitForTimeout(1_500);
  const during = await peekProbe(page);
  saveJson(OUT, "issue-9-raf-suspended.json", {
    growthStepsWhileSuspended: during.growths.length - before,
    firstPaintMs: during.paint - during.start,
  });
  console.log("issue-9 raf suspended growths", during.growths.length - before);
  // 1.5s 里至少 5 次可见增长：攒到最后一帧才落的话这里是 1（或 0）。
  expect(during.growths.length - before).toBeGreaterThanOrEqual(5);

  await releaseRaf(page);
  await expect(running).toHaveAttribute("data-running", "false", { timeout: 150_000 });
  const stats = statsOf(await readProbe(page));
  saveJson(OUT, `issue-9-raf-suspended-after.json`, stats);
  // 恢复之后不许出现「一次落完整段」：最大单次增量不能占掉大半正文。
  expect(stats.maxSharePct).toBeLessThan(60);
  expect(stats.totalChars).toBeGreaterThan(200);
});

/** 流式中的 1440 / 720 截图：正文在长任务之后仍一段段往外长，不糊成一坨。 */
test("长流式正文证据截图 1440/720", async ({ page, request }) => {
  test.setTimeout(180_000);
  ensureDir(OUT);
  const sessionId = await seed(request, writeSingleFixture());

  await open(page, sessionId);
  const input = page.getByTestId("composer-input");
  await input.fill("长任务：跑个慢命令，再把结论整段写出来");
  await input.press("Enter");
  await expect(input).toHaveValue("", { timeout: 15_000 });

  const running = page.getByTestId("turn-group").last();
  await expect(running).toHaveAttribute("data-running", "true", { timeout: 30_000 });
  await expect
    .poll(async () => assistantLength(page), { timeout: 30_000, intervals: [200] })
    .toBeGreaterThan(200);
  await shot(page, OUT, `issue-9-stream-1440.png`);
  await page.setViewportSize({ width: 720, height: 900 });
  await page.waitForTimeout(300);
  await shot(page, OUT, `issue-9-stream-720.png`);
  await page.setViewportSize({ width: 1440, height: 900 });

  await expect(running).toHaveAttribute("data-running", "false", { timeout: 150_000 });
});
