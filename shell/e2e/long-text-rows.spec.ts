import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { expandTurns, revealAll } from "./reveal";
import { ensureDir, EVIDENCE, shotOf } from "./evidence";

/**
 * 复发问题：过程行（思考 / 工具）里的长文本把折叠行撑破。
 *
 * 三条判据（都只看真实布局，jsdom 里量不到）：
 * 1. 折叠态只留标题行：正文不进 DOM，行高不随正文长度变化。
 * 2. 展开/折叠箭头贴标题：箭头左缘到标题右缘的间距长短内容下一致（同一左侧簇）。
 * 3. 展开态正文不横向越界：scrollWidth <= clientWidth（无空格长英文 / URL / 超长单词）。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/long-text-wrap";
const active = new Set<string>();

/** 用户截图里那段：带空格的长英文，旧版折叠态把它挤到右侧裁断。 */
const SHOT_TEXT =
  'The user wrote "kk". This is ambiguous — just a casual message. Likely a greeting/test. No task. I should just respond briefly. Maybe ask what they need? Keep it short, no goal creation.';
const NO_SPACE =
  "TheuserwrotetkkThisisambiguousjustacasualmessageLikelyagreetingtestNotaskIshouldjustrespondbrieflyMaybeaskwhattheyneedKeepitshortnogoalcreation";
const LONG_URL = `https://example.com/${"a".repeat(120)}/very/long/path?${"param=value&".repeat(20)}`;
const LONG_WORD = "Supercalifragilisticexpialidocious".repeat(8);
/** bash 输出一整行不含空格的 token：结果的 <pre> 不许横向越界。 */
const LONG_TOKEN = "z".repeat(300);

interface FixtureTurn {
  content: string;
  deltas: string[];
  reasoning_deltas?: string[];
  tool_calls?: Array<{ id: string; name: string; arguments: Record<string, string> }>;
  finish_reason: string;
}

function reasoning(text: string): FixtureTurn {
  return {
    content: "收到。",
    deltas: ["收到。"],
    reasoning_deltas: [text],
    finish_reason: "stop",
  };
}

function bash(id: string, command: string): FixtureTurn {
  return {
    content: "",
    deltas: [],
    reasoning_deltas: [],
    tool_calls: [{ id, name: "bash", arguments: { command } }],
    finish_reason: "tool_calls",
  };
}

function final(): FixtureTurn {
  return { content: "完成。", deltas: ["完成。"], reasoning_deltas: [], finish_reason: "stop" };
}

/** 助手正文：无空格长串（URL / 超长单词）也只许在正文宽度内折行。 */
function message(text: string): FixtureTurn {
  return { content: text, deltas: [text], reasoning_deltas: [], finish_reason: "stop" };
}

function writeFixture(name: string, turns: readonly FixtureTurn[]): string {
  const path = `${process.cwd()}/.e2e/${name}.json`;
  writeFileSync(path, `${JSON.stringify(turns, null, 2)}\n`);
  return path;
}

async function seed(api: APIRequestContext, name: string, fixture: string): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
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

async function runTurns(api: APIRequestContext, sessionId: string, times: number): Promise<void> {
  for (let index = 1; index <= times; index += 1) {
    const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
      headers: HEADERS,
      data: { content: `第 ${index} 问` },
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
  await expandTurns(page);
}

interface Box {
  x: number;
  width: number;
  height: number;
}

async function boxOf(locator: Locator): Promise<Box> {
  const box = await locator.boundingBox();
  expect(box).not.toBeNull();
  return { x: box!.x, width: box!.width, height: box!.height };
}

/**
 * 箭头左缘 − 标题块右缘：同一左侧簇里应是个固定的小间距。
 * 量标题块（`.step-title`，单行截断的那个盒子）而不是内部文字 span：截断时文字盒
 * 仍按 nowrap 的最大宽度铺开，量它会得到负值。
 */
async function chevronGap(row: Locator, chevronId: string): Promise<number> {
  const title = await boxOf(row.locator(".step-title"));
  const chevron = await boxOf(row.getByTestId(chevronId));
  return chevron.x - (title.x + title.width);
}

async function overflow(locator: Locator): Promise<{ scrollWidth: number; clientWidth: number }> {
  return locator.evaluate((node) => ({
    scrollWidth: node.scrollWidth,
    clientWidth: node.clientWidth,
  }));
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
  await page.setViewportSize({ width: 1280, height: 800 });
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("折叠态只留标题行：正文不进 DOM，行高不随长英文变化", async ({ page, request }) => {
  ensureDir(OUT);
  const fixture = writeFixture("long-text-collapsed", [reasoning(SHOT_TEXT)]);
  const sessionId = await seed(request, "ws-long-text-collapsed", fixture);
  await runTurns(request, sessionId, 1);
  await open(page, sessionId);

  const turn = page.getByTestId("turn-block").last();
  const row = page.getByTestId("reasoning-row").last();
  await expect(row).toBeVisible();
  if (EVIDENCE) await shotOf(turn, OUT, "01-collapsed.png");

  // 折叠态：没有展开体，也不许把正文的任意一行当摘要露出来。
  await expect(row.locator('[role="region"]')).toHaveCount(0);
  await expect(row).not.toContainText("The user wrote");
  await expect(row.locator(".whitespace-pre-wrap")).toHaveCount(0);

  // 行高稳定在标题行（13px 字 / 20px 行盒 + 上下内距），不被正文撑高。
  const { height } = await boxOf(row);
  expect(height).toBeLessThanOrEqual(32);
});

test("箭头贴标题：长短标题下相对位置一致，展开不改变", async ({ page, request }) => {
  ensureDir(OUT);
  const fixture = writeFixture("long-text-chevron", [
    bash("call-short", "echo hi"),
    final(),
    bash("call-long", `echo ${"q".repeat(240)}`),
    final(),
  ]);
  const sessionId = await seed(request, "ws-long-text-chevron", fixture);
  await runTurns(request, sessionId, 2);
  await open(page, sessionId);

  const rows = page.getByTestId("tool-row");
  await expect(rows).toHaveCount(2);
  const collapsed: number[] = [];
  for (let index = 0; index < 2; index += 1) {
    collapsed.push(await chevronGap(rows.nth(index), "tool-row-chevron"));
  }
  // 短标题（echo hi）与长标题（240 个 q）下箭头都在标题右侧同一个 8px 间距上。
  // 亚像素：滚动条出现会挪整个行，留 2px 容差（"不漂到行尾"的判据仍是量级）。
  expect(collapsed[0]).toBeGreaterThanOrEqual(0);
  expect(collapsed[0]).toBeLessThanOrEqual(12);
  expect(Math.abs(collapsed[1]! - collapsed[0]!)).toBeLessThanOrEqual(2);

  await rows.nth(1).locator("button[aria-expanded]").click();
  await expect(rows.nth(1)).toHaveAttribute("data-expanded", "true");
  const expanded = await chevronGap(rows.nth(1), "tool-row-chevron");
  expect(Math.abs(expanded - collapsed[1]!)).toBeLessThanOrEqual(2);
});

test("展开态正文不横向越界：无空格长英文 / URL / 超长单词", async ({ page, request }) => {
  ensureDir(OUT);
  const fixture = writeFixture("long-text-expanded", [
    reasoning(SHOT_TEXT),
    reasoning(NO_SPACE),
    reasoning(LONG_URL),
    reasoning(LONG_WORD),
    bash("call-token", `printf '%s' ${LONG_TOKEN}`),
    final(),
    message(LONG_URL),
  ]);
  const sessionId = await seed(request, "ws-long-text-expanded", fixture);
  await runTurns(request, sessionId, 6);
  await open(page, sessionId);

  const rows = page.getByTestId("reasoning-row");
  await expect(rows).toHaveCount(4);
  // 截图取第一轮的思考行（用户截图那段英文）所在的轮块。
  const firstTurn = page.getByTestId("turn-block").first();

  for (let index = 0; index < 4; index += 1) {
    const row = rows.nth(index);
    await row.locator("button[aria-expanded]").click();
    await expect(row).toHaveAttribute("data-expanded", "true");
    const body = row.locator('[role="region"]');
    const { scrollWidth, clientWidth } = await overflow(body);
    expect(scrollWidth, `思考正文第 ${index + 1} 种串`).toBeLessThanOrEqual(clientWidth);
    // 长串不是被裁掉：真的折了行（容器高度明显大于单行）。
    const { height } = await boxOf(body);
    expect(height, `思考正文第 ${index + 1} 种串高度`).toBeGreaterThan(30);
  }
  if (EVIDENCE) await shotOf(firstTurn, OUT, "02-expanded.png");

  // 工具结果：一整行 300 个 z 也不许横向滚动。
  const toolRow = page.getByTestId("tool-row").last();
  await toolRow.locator("button[aria-expanded]").click();
  await expect(toolRow).toHaveAttribute("data-expanded", "true");
  const result = toolRow.locator("pre").last();
  const toolOverflow = await overflow(result);
  expect(toolOverflow.scrollWidth).toBeLessThanOrEqual(toolOverflow.clientWidth);

  // 消息正文同样是长文本容器：无空格 URL 也不许顶出正文宽度。
  const body = page
    .locator('[data-testid="message-row"][data-role="assistant"]')
    .last()
    .locator(".msg-body");
  const bodyOverflow = await overflow(body);
  expect(bodyOverflow.scrollWidth).toBeLessThanOrEqual(bodyOverflow.clientWidth);
});
