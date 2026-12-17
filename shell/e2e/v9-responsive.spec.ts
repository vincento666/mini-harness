import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/interaction-summary-collapse";
const active = new Set<string>();


/**
 * issue #9 的复现场景：前面 10 轮历史（画布要滚得动），最后一轮是长思考 +
 * 400 段补充思考 + 300 段流式正文，中间夹一个 `sleep 4` 的命令，留出「执行中」窗口。
 */
function writeLongFixture(): string {
  const path = `${process.cwd()}/.e2e/v9-long-stream.json`;
  const prep = Array.from({ length: 10 }, (_, index) => ({
    content: `准备第 ${index + 1} 轮。`,
    deltas: [`准备第 ${index + 1} 轮。`],
    finish_reason: "stop",
  }));
  const long = [
    {
      content: "",
      deltas: [],
      reasoning_deltas: Array.from(
        { length: 1500 },
        (_, index) => `第 ${index + 1} 段思考：先读一下笔记，再决定下一步动作。`,
      ),
      tool_calls: [{ id: "call-read-v9", name: "read", arguments: { file_path: "notes.txt" } }],
      finish_reason: "tool_calls",
    },
    {
      content: "",
      deltas: [],
      reasoning_deltas: Array.from(
        { length: 400 },
        (_, index) => `第 ${index + 1} 段补充思考：命令跑完再写摘要。`,
      ),
      tool_calls: [{ id: "call-bash-v9", name: "bash", arguments: { command: "sleep 4" } }],
      finish_reason: "tool_calls",
    },
    {
      content: Array.from({ length: 300 }, (_, index) => `第 ${index + 1} 句流式正文。`).join(""),
      deltas: Array.from({ length: 300 }, (_, index) => `第 ${index + 1} 句流式正文。`),
      finish_reason: "stop",
    },
  ];
  writeFileSync(path, `${JSON.stringify([...prep, ...long], null, 2)}\n`);
  return path;
}

async function seed(api: APIRequestContext, fixture: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/ws-v9-responsive`;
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
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

async function send(page: Page, text: string): Promise<void> {
  const input = page.getByTestId("composer-input");
  await input.fill(text);
  await expect(input).toHaveValue(text);
  const button = page.getByTestId("composer-send");
  await expect(button).toBeEnabled({ timeout: 15_000 });
  await button.click();
  // 发送被宿主拒了（busy / error）时草稿不会被清空：这里显式失败，别让后面等成超时。
  await expect(input).toHaveValue("", { timeout: 15_000 });
}

interface Probe {
  frames: number[];
  longTasks: number[];
  clicks: number[];
  scrollMoves: number;
  scrollable: boolean;
}

interface Stats {
  samples: number;
  longTasks: number;
  clicks: number;
  scrollMoves: number;
  scrollable: boolean;
  maxGapMs: number;
  p95GapMs: number;
  gapsOver200: number;
  maxLongTaskMs: number;
  longTaskTotalMs: number;
  maxClickMs: number;
  p95ClickMs: number;
}

function percentile(values: readonly number[], ratio: number): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((left, right) => left - right);
  const index = Math.min(sorted.length - 1, Math.floor(sorted.length * ratio));
  return Math.round((sorted[index] ?? 0) * 10) / 10;
}

function statsOf(probe: Probe): Stats {
  return {
    samples: probe.frames.length,
    longTasks: probe.longTasks.length,
    clicks: probe.clicks.length,
    scrollMoves: probe.scrollMoves,
    scrollable: probe.scrollable,
    maxGapMs: Math.round(Math.max(0, ...probe.frames) * 10) / 10,
    p95GapMs: percentile(probe.frames, 0.95),
    gapsOver200: probe.frames.filter((gap) => gap > 200).length,
    maxLongTaskMs: Math.round(Math.max(0, ...probe.longTasks) * 10) / 10,
    longTaskTotalMs: Math.round(probe.longTasks.reduce((sum, item) => sum + item, 0)),
    maxClickMs: Math.round(Math.max(0, ...probe.clicks) * 10) / 10,
    p95ClickMs: percentile(probe.clicks, 0.95),
  };
}

/**
 * 页面内探针：rAF 帧间隔、`longtask`、以及每 120ms 真点一次交互总标题 +
 * 滚一下画布；点击延迟量「点到 `aria-expanded` 翻转」的间隔。
 */
async function installProbe(page: Page): Promise<void> {
  await page.evaluate(() => {
    const probe = {
      frames: [] as number[],
      longTasks: [] as number[],
      clicks: [] as number[],
      scrollMoves: 0,
      scrollable: false,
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
    let direction = 1;
    probe.timer = window.setInterval(() => {
      const canvas = document.querySelector('[data-testid="canvas-scroll"]');
      if (canvas !== null) {
        probe.scrollable = probe.scrollable || canvas.scrollHeight > canvas.clientHeight;
        canvas.scrollTop += 120 * direction;
        if (canvas.scrollTop <= 0 || canvas.scrollTop + canvas.clientHeight >= canvas.scrollHeight) {
          direction = -direction;
        }
        probe.scrollMoves += 1;
      }
      const titles = document.querySelectorAll('[data-testid="interaction-title"]');
      const button = titles[titles.length - 1];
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

async function readProbe(page: Page): Promise<Probe> {
  return page.evaluate(() => {
    const probe = (window as unknown as { __probe: Probe & { timer: number } }).__probe;
    window.clearInterval(probe.timer);
    return {
      frames: probe.frames,
      longTasks: probe.longTasks,
      clicks: probe.clicks,
      scrollMoves: probe.scrollMoves,
      scrollable: probe.scrollable,
    };
  });
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
  await page.setViewportSize({ width: 1440, height: 900 });
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("执行中连续滚动与点击仍响应（issue #9）", async ({ page, request }) => {
  test.setTimeout(180_000);
  mkdirSync(OUT, { recursive: true });
  const fixture = writeLongFixture();
  const sessionId = await seed(request, fixture);

  // 先攒 10 轮历史：画布滚得动，长会话的派生成本才是真实量级。
  // 走宿主 API 发送，避免在 UI 上连续抢 composer 的忙闲态。
  for (let index = 1; index <= 10; index += 1) {
    const sent = await request.post(`/api/sessions/${sessionId}/messages`, {
      headers: HEADERS,
      data: { content: `准备 ${index}` },
    });
    expect(sent.status()).toBe(202);
    await expect
      .poll(
        async () => {
          const response = await request.get("/api/sessions", { headers: HEADERS });
          const body = (await response.json()) as {
            sessions: Array<{ session_id: string; status: string; turns: number }>;
          };
          const entry = body.sessions.find((item) => item.session_id === sessionId);
          if (entry === undefined) return "missing";
          // 只看到 idle 不够：POST 之后状态还没翻成 running 时也会是 idle。
          return entry.status === "idle" && entry.turns >= index ? "settled" : entry.status;
        },
        { timeout: 60_000 },
      )
      .toBe("settled");
  }

  await open(page, sessionId);
  await installProbe(page);
  await send(page, "长任务：连读带跑，最后给摘要");
  await page.waitForTimeout(5_000);
  const sessionsBody = (await (await request.get("/api/sessions", { headers: HEADERS })).json()) as {
    sessions: Array<{ session_id: string; turns: number; status: string }>;
  };
  const dom = await page.evaluate(() => ({
    groups: document.querySelectorAll('[data-testid="interaction-group"]').length,
    pending: document.querySelectorAll('[data-testid="pending-message"]').length,
    rows: document.querySelectorAll('[data-testid="message-row"]').length,
    error: document.querySelector('[data-testid="composer-error"]')?.textContent ?? null,
  }));
  console.log(
    "issue-9 debug",
    JSON.stringify({
      host: sessionsBody.sessions.find((item) => item.session_id === sessionId) ?? null,
      dom,
    }),
  );

  // 执行中：交互总标题处于 running，探针在这段时间里持续滚动与开合。
  const running = page.getByTestId("interaction-group").last();
  await expect(running).toHaveAttribute("data-state", "running", { timeout: 30_000 });
  await expect(running).toHaveAttribute("data-state", "done", { timeout: 90_000 });

  const stats = statsOf(await readProbe(page));
  writeFileSync(`${OUT}/issue-9-metrics.json`, `${JSON.stringify(stats, null, 2)}\n`);
  console.log("issue-9 metrics", JSON.stringify(stats));

  expect(stats.scrollable).toBe(true);
  expect(stats.scrollMoves).toBeGreaterThan(5);
  expect(stats.clicks).toBeGreaterThanOrEqual(3);
  // 执行中主线程不得被单次长任务冻住：帧间隔与长任务都压在 250ms 以内。
  expect(stats.maxGapMs).toBeLessThan(250);
  expect(stats.gapsOver200).toBeLessThanOrEqual(2);
  expect(stats.maxLongTaskMs).toBeLessThan(250);
  expect(stats.maxClickMs).toBeLessThan(1_000);
});
