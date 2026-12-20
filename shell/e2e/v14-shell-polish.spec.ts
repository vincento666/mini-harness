/**
 * C16 壳层收口：回到最新、正文文件链接、回合文件汇总卡片、视图菜单、侧栏密度。
 * 夹具在运行时写进 `.e2e/`，会话用 mock provider 真实跑一遍工具链。
 */
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { ensureDir, shot, shotOf } from "./evidence";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const WORKSPACES_KEY = "shell:workspaces:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/interaction-summary-collapse";
const WORKSPACE = `${process.cwd()}/.e2e/ws-v14`;

const SETTINGS = {
  profiles: [],
  defaults: { preset: "standard" },
  display: { theme: "system", showCodes: false },
  notifications: { enabled: false },
};

const WORKSPACES = {
  version: 1,
  workspaces: [
    {
      id: "w-e2e",
      path: WORKSPACE,
      title: "e2e",
      defaults: { preset: "standard" },
      createdAt: "2026-12-17T00:00:00.000Z",
    },
  ],
  order: ["w-e2e"],
};

const active = new Set<string>();

/** 一次交互里读、改、写各一个文件，最终总结直接写文件名（不是 Markdown 链接）。 */
function writeChangeFixture(): string {
  const path = `${process.cwd()}/.e2e/v14-change.json`;
  const entries = [
    {
      content: "",
      deltas: [],
      tool_calls: [{ id: "c-read", name: "read", arguments: { file_path: "notes.txt" } }],
      finish_reason: "tool_calls",
      usage: { input_tokens: 5, output_tokens: 20 },
    },
    {
      content: "",
      deltas: [],
      tool_calls: [
        {
          id: "c-edit",
          name: "edit",
          arguments: { file_path: "notes.txt", old_string: "two", new_string: "TWO" },
        },
        {
          id: "c-write",
          name: "write",
          arguments: { file_path: "out/report.md", content: "# 报告\n内容\n" },
        },
      ],
      finish_reason: "tool_calls",
      usage: { input_tokens: 5, output_tokens: 20 },
    },
    {
      content: "改好了 notes.txt，报告写在 out/report.md。",
      deltas: ["改好了 ", "notes.txt", "，报告写在 ", "out/report.md", "。"],
      finish_reason: "stop",
      usage: { input_tokens: 5, output_tokens: 20 },
    },
  ];
  writeFileSync(path, `${JSON.stringify(entries, null, 2)}\n`);
  return path;
}

/** 多轮历史：把画布撑高，才能上翻出「回到最新」。 */
function writeHistoryFixture(turns = 10): string {
  const path = `${process.cwd()}/.e2e/v14-history.json`;
  const entries = Array.from({ length: turns }, (_, index) => ({
    content: `第 ${index + 1} 轮：先读笔记，再核对上下文，最后给出可以复用的摘要。`,
    deltas: [`第 ${index + 1} 轮`, "：先读笔记，再核对上下文，最后给出可以复用的摘要。"],
    finish_reason: "stop",
  }));
  writeFileSync(path, `${JSON.stringify(entries, null, 2)}\n`);
  return path;
}

/** 长任务：留出观察「运行中」这一行与开合的时间。 */
function writeSlowFixture(): string {
  const path = `${process.cwd()}/.e2e/v14-slow.json`;
  const entries = [
    {
      content: "",
      deltas: [],
      tool_calls: [{ id: "c-sleep", name: "bash", arguments: { command: "sleep 8" } }],
      finish_reason: "tool_calls",
      usage: { input_tokens: 5, output_tokens: 20 },
    },
    { content: "命令跑完了。", deltas: ["命令跑完了。"], finish_reason: "stop", usage: { input_tokens: 5, output_tokens: 10 } },
  ];
  writeFileSync(path, `${JSON.stringify(entries, null, 2)}\n`);
  return path;
}

async function seed(api: APIRequestContext, fixture: string): Promise<string> {
  mkdirSync(`${WORKSPACE}/out`, { recursive: true });
  writeFileSync(`${WORKSPACE}/notes.txt`, "one\ntwo\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace: WORKSPACE, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

/** 逐个发消息并等会话回 idle：mock 夹具按模型请求顺序消费。 */
async function runTurns(api: APIRequestContext, sessionId: string, turns: number): Promise<void> {
  for (let index = 1; index <= turns; index += 1) {
    const sent = await api.post(`/api/sessions/${sessionId}/messages`, {
      headers: HEADERS,
      data: { content: `第 ${index} 步` },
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
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("composer-input")).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings, workspacesKey, workspaces]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
      localStorage.setItem(workspacesKey, workspaces);
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, JSON.stringify(SETTINGS), WORKSPACES_KEY, JSON.stringify(WORKSPACES)] as const,
  );
  await page.setViewportSize({ width: 1440, height: 900 });
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("正文文件名可点、回合结束有文件汇总卡片，点开右栏 diff", async ({ page, request }) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(request, writeChangeFixture());
  await runTurns(request, sessionId, 1);
  await open(page, sessionId);
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 30_000 });
  const interaction = page.getByTestId("turn-block").last();
  const turn = page.getByTestId("turn-group").last();
  await expect(turn).toHaveAttribute("data-running", "false", {
    timeout: 20_000,
  });
  // 轮标题行只有「已完成，用时 …」与折叠箭头：没有指标块、竖线或速率。
  await expect(page.getByTestId("turn-group-title")).toHaveText(
    /^已完成，用时 /,
  );
  await expect(turn).toHaveText(/^已完成，用时 /);
  for (const id of [
    "interaction-title",
    "interaction-metrics",
    "interaction-sep",
    "interaction-rate",
  ]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }
  const layout = await turn.evaluate((element) => {
    const edge = (selector: string, side: "left" | "right"): number => {
      const node = element.querySelector<HTMLElement>(selector);
      return node === null ? -1 : Math.round(node.getBoundingClientRect()[side]);
    };
    const centerY = (selector: string): number => {
      const node = element.querySelector<HTMLElement>(selector);
      if (node === null) return -1;
      const box = node.getBoundingClientRect();
      return Math.round(box.top + box.height / 2);
    };
    const canvas = element.closest(".messages");
    const head = element.getBoundingClientRect();
    return {
      canvasLeft: canvas === null ? -1 : Math.round(canvas.getBoundingClientRect().left),
      canvasRight: canvas === null ? -1 : Math.round(canvas.getBoundingClientRect().right),
      headLeft: Math.round(head.left),
      headRight: Math.round(head.right),
      titleRight: edge('[data-testid="turn-group-title"]', "right"),
      chevronLeft: edge(".turn-chev", "left"),
      chevronRight: edge(".turn-chev", "right"),
      titleCenterY: centerY('[data-testid="turn-group-title"]'),
      chevronCenterY: centerY(".turn-chev"),
    };
  });
  // 箭头紧跟标题、同一行居中；标题行与画布左缘对齐，箭头不挂到行尾。
  expect(layout.chevronLeft).toBeGreaterThanOrEqual(layout.titleRight);
  expect(layout.chevronLeft - layout.titleRight).toBeLessThanOrEqual(12);
  expect(Math.abs(layout.chevronCenterY - layout.titleCenterY)).toBeLessThanOrEqual(2);
  expect(layout.headLeft - layout.canvasLeft).toBeLessThanOrEqual(1);
  expect(layout.canvasRight - layout.chevronRight).toBeGreaterThan(24);
  // 轮标题行本身单独留一张：标题 + 箭头。
  await shotOf(interaction, OUT, `c16-header-rate-1440.png`);

  // 展开后过程行整块出现；标题行不新增任何统计文字。
  const titleToggle = turn.getByTestId("turn-title-button");
  await titleToggle.click();
  await expect(turn).toHaveAttribute("data-open", "true");
  await expect(turn).toHaveText(/^已完成，用时 /);
  await expect(page.getByTestId("tool-row")).toHaveCount(3);
  await shotOf(interaction, OUT, `c16-header-expanded-1440.png`);
  await titleToggle.click();
  await expect(page.getByTestId("tool-row")).toHaveCount(0);

  // 底部统计整行居中：内容块的中心与 composer 内容区中心对齐。
  const usage = await page.evaluate(() => {
    const toggle = document.querySelector<HTMLElement>('[data-testid="usage-toggle"]');
    const inner = document.querySelector<HTMLElement>(".composer-inner");
    if (toggle === null || inner === null) return null;
    const toggleBox = toggle.getBoundingClientRect();
    const innerBox = inner.getBoundingClientRect();
    return {
      toggleCenter: Math.round(toggleBox.left + toggleBox.width / 2),
      innerCenter: Math.round(innerBox.left + innerBox.width / 2),
    };
  });
  expect(usage).not.toBeNull();
  expect(Math.abs(usage!.toggleCenter - usage!.innerCenter)).toBeLessThanOrEqual(2);

  // 助手消息动作行最右显示本回合消耗（四桶合计，输入含缓存 + 输出）。
  const summaryRow = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
  const tokenBadge = summaryRow.getByTestId("message-tokens");
  await expect(tokenBadge).toBeVisible();
  await expect(tokenBadge).toHaveText(/^\d[\d,]*(\.\d+)?(k|m)? tokens$/);
  const badge = await summaryRow.evaluate((element) => {
    const actions = element.querySelector<HTMLElement>('[data-testid="message-actions"]');
    const tokens = element.querySelector<HTMLElement>('[data-testid="message-tokens"]');
    if (actions === null || tokens === null) return null;
    return {
      actionsRight: Math.round(actions.getBoundingClientRect().right),
      tokensRight: Math.round(tokens.getBoundingClientRect().right),
      actionsLast: actions.lastElementChild === tokens,
    };
  });
  expect(badge).not.toBeNull();
  expect(badge!.actionsLast).toBe(true);
  expect(badge!.actionsRight - badge!.tokensRight).toBeLessThanOrEqual(4);
  await shotOf(summaryRow, OUT, `c16-message-tokens-1440.png`);

  // 正文里两个已修改文件名都是可点击链接，没改过的「tasks.md」不在此列。
  const links = page.getByTestId("file-link");
  await expect(links).toHaveCount(2, { timeout: 10_000 });
  expect(await links.evaluateAll((nodes) => nodes.map((node) => node.getAttribute("data-path")))).toEqual([
    "notes.txt",
    "out/report.md",
  ]);

  // 回合结束的文件汇总卡片：两个文件、总增删、可展开。
  const card = page.getByTestId("file-summary-card");
  await expect(card).toBeVisible();
  await expect(card).toContainText("已编辑 2 个文件");
  await expect(card.getByTestId("file-summary-row")).toHaveCount(2);
  await expect(card.getByTestId("file-summary-total")).toContainText(/^\+\d+/);
  await shot(page, OUT, `c16-files-1440.png`);

  // 点卡片一行 → 右栏「代码变更」并选中该文件。
  await card.getByTestId("file-summary-row").last().click();
  await expect(page.getByTestId("right-tab-changes")).toHaveAttribute("aria-selected", "true");
  await expect(
    page.locator('[data-testid="change-file"][data-path="out/report.md"]'),
  ).toHaveAttribute("aria-selected", "true");

  // 正文内链同样打开右栏文件页。
  await links.first().click();
  await expect(page.getByTestId("right-tab-file")).toHaveAttribute("aria-selected", "true");

  // 收掉右栏再拍 720：卡片与链接本身不被浮层压住。
  await page.getByTestId("right-rail-toggle").click();
  await page.setViewportSize({ width: 720, height: 800 });
  await shotOf(interaction, OUT, `c16-header-rate-720.png`);
  await shotOf(summaryRow, OUT, `c16-message-tokens-720.png`);
  await shot(page, OUT, `c16-files-720.png`);
});

test("回到最新是 composer 正上方居中的圆边框箭头", async ({ page, request }) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(request, writeHistoryFixture());
  await runTurns(request, sessionId, 10);
  await open(page, sessionId);
  await expect(page.getByTestId("message-row").last()).toContainText("第 10 轮", {
    timeout: 20_000,
  });

  const canvas = page.getByTestId("canvas-scroll");
  await canvas.evaluate((element) => {
    element.scrollTop = 0;
  });
  const button = page.getByTestId("back-to-bottom");
  await expect(button).toBeVisible();
  // 打开会话时 composer 有一次 FLIP 位移：等它落位再量几何。
  await expect
    .poll(async () =>
      page.evaluate(() => {
        const dock = document.querySelector<HTMLElement>(".composer-dock");
        return dock === null ? "missing" : getComputedStyle(dock).transform;
      }),
    )
    .toBe("none");

  const geometry = async () =>
    page.evaluate(() => {
      const latest = document.querySelector<HTMLElement>('[data-testid="back-to-bottom"]');
      const dock = document.querySelector<HTMLElement>(".composer-dock");
      const inner = document.querySelector<HTMLElement>(".composer-inner");
      if (latest === null || dock === null || inner === null) return null;
      const latestBox = latest.getBoundingClientRect();
      const dockBox = dock.getBoundingClientRect();
      const innerBox = inner.getBoundingClientRect();
      return {
        buttonCenter: Math.round(latestBox.left + latestBox.width / 2),
        innerCenter: Math.round(innerBox.left + innerBox.width / 2),
        buttonBottom: Math.round(latestBox.bottom),
        dockTop: Math.round(dockBox.top),
        width: Math.round(latestBox.width),
        height: Math.round(latestBox.height),
      };
    });

  const wide = await geometry();
  expect(wide).not.toBeNull();
  // 圆形按钮、水平居中于 composer、贴在 composer 上方。
  expect(wide!.width).toBe(wide!.height);
  expect(Math.abs(wide!.buttonCenter - wide!.innerCenter)).toBeLessThanOrEqual(2);
  expect(wide!.buttonBottom).toBeLessThanOrEqual(wide!.dockTop + 2);
  // 贴近 composer 上沿：只留几像素内边距，不再悬在画布中间。
  expect(wide!.dockTop - wide!.buttonBottom).toBeLessThanOrEqual(4);
  await shot(page, OUT, `c16-back-to-latest-1440.png`);

  await page.setViewportSize({ width: 720, height: 800 });
  await expect(button).toBeVisible();
  const narrow = await geometry();
  expect(narrow).not.toBeNull();
  expect(Math.abs(narrow!.buttonCenter - narrow!.innerCenter)).toBeLessThanOrEqual(2);
  await shot(page, OUT, `c16-back-to-latest-720.png`);

  await button.click();
  await expect(button).toHaveCount(0);
});

test("运行中：轮标题只写当前动作，行尾没有统计，也没有第二条「执行中」", async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(request, writeSlowFixture());
  await open(page, sessionId);

  await page.getByTestId("composer-input").fill("跑一下 sleep");
  await page.getByTestId("composer-send").click();
  const block = page.getByTestId("turn-block").last();
  await expect(block).toHaveAttribute("data-state", "running", { timeout: 20_000 });
  const turn = page.getByTestId("turn-group").last();
  await expect(turn).toHaveAttribute("data-running", "true");
  await expect(page.getByTestId("turn-group-title")).toHaveText("正在运行命令", {
    timeout: 10_000,
  });
  // 行尾没有用时、速率与统计块：按钮文本就是标题本身。
  await expect(turn).toHaveText("正在运行命令");
  for (const id of [
    "interaction-title",
    "interaction-elapsed",
    "interaction-sep",
    "interaction-metrics",
    "interaction-rate",
    "turn-group-meta",
  ]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }
  // 分层：轮标题保留相位词；过程行只说动作；底部状态条报会话进度，不重复相位词。
  // 运行中的轮默认折叠，先点开标题再校验过程行。
  await turn.getByTestId("turn-title-button").click();
  await expect(turn).toHaveAttribute("data-open", "true");
  await expect(page.getByTestId("tool-row-title")).toHaveText("bash · sleep 8");
  await expect(page.getByTestId("tool-row-title")).not.toContainText("正在");
  const live = page.getByTestId("live-latest");
  await expect(live).toContainText("第 1 轮 · 第 1 步");
  await expect(live).not.toContainText("正在");
  await expect(page.getByText("执行中", { exact: true })).toHaveCount(0);

  // 收起后过程行全部离开 DOM，只留标题行，没有预览行。
  await turn.getByTestId("turn-title-button").click();
  await expect(turn).toHaveAttribute("data-open", "false");
  await expect(page.getByTestId("turn-preview")).toHaveCount(0);
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await expect(turn).toHaveText("正在运行命令");

  await shot(page, OUT, `c16-running-1440.png`);

  await page.setViewportSize({ width: 720, height: 800 });
  await expect(page.getByTestId("turn-group-title")).toHaveText("正在运行命令");
  await shot(page, OUT, `c16-running-720.png`);

  await expect(block).toHaveAttribute("data-state", "done", { timeout: 30_000 });
});

test("视图菜单三组都生效；侧栏新建按钮与背景拉开、组头 hover 出「+」", async ({ page, request }) => {
  test.setTimeout(120_000);
  ensureDir(OUT);
  const sessionId = await seed(request, writeHistoryFixture(2));
  await runTurns(request, sessionId, 2);
  await open(page, sessionId);

  // 三组标题与各自勾选（图 2）。
  await page.getByTestId("group-view-toggle").click();
  const menu = page.getByTestId("view-menu");
  await expect(menu).toBeVisible();
  for (const label of ["分组方式", "排序方式", "筛选会话"]) {
    await expect(menu.getByText(label, { exact: true })).toBeVisible();
  }
  await expect(page.getByTestId("view-mode-grouped")).toHaveAttribute("aria-checked", "true");
  await expect(page.getByTestId("view-sort-recent")).toHaveAttribute("aria-checked", "true");
  await expect(page.getByTestId("view-filter-hide")).toHaveAttribute("aria-checked", "true");
  await shot(page, OUT, `c16-view-menu-1440.png`);

  await page.getByTestId("view-mode-flat").click();
  await expect(page.locator(".session-groups")).toHaveClass(/is-flat/);
  await page.getByTestId("group-view-toggle").click();
  await expect(page.getByTestId("view-mode-flat")).toHaveAttribute("aria-checked", "true");
  // 切回按工作区，组头才回到画面上做 hover。
  await page.getByTestId("view-mode-grouped").click();
  await expect(page.locator(".session-groups")).not.toHaveClass(/is-flat/);

  // 侧栏：新建会话按钮底色与侧栏背景不同；组头 hover 出新建「+」。
  const contrast = await page.evaluate(() => {
    const sidebar = document.querySelector<HTMLElement>('[data-testid="session-sidebar"]');
    const button = document.querySelector<HTMLElement>('[data-testid="new-session-open"]');
    if (sidebar === null || button === null) return null;
    return {
      sidebar: getComputedStyle(sidebar).backgroundColor,
      button: getComputedStyle(button).backgroundColor,
      paddingLeft: parseFloat(getComputedStyle(sidebar).paddingLeft),
    };
  });
  expect(contrast).not.toBeNull();
  expect(contrast!.button).not.toBe(contrast!.sidebar);
  expect(contrast!.paddingLeft).toBeGreaterThanOrEqual(8);

  const group = page.getByTestId("session-group").first();
  const plus = page.getByTestId("workspace-new-session-w-e2e");
  await group.getByTestId("workspace-select-w-e2e").hover();
  await expect(plus).toBeVisible();
  await expect(plus).toHaveAttribute("aria-label", /新建会话/);

  // 组头 hover：标题、文件夹图标与折叠箭头作为整体一起提亮；底色与下划线都不变。
  const head = await group.getByTestId("workspace-select-w-e2e").evaluate((node) => {
    const read = (selector: string) => {
      const element = node.querySelector<HTMLElement>(selector);
      return element === null ? null : getComputedStyle(element).color;
    };
    const toggle = getComputedStyle(node);
    return {
      name: read(".group-name"),
      icon: read(".group-icon"),
      chev: read(".group-chev"),
      background: toggle.backgroundColor,
      decoration: toggle.textDecorationLine,
    };
  });
  expect(head.chev).not.toBeNull();
  expect(head.icon).toBe(head.name);
  expect(head.chev).toBe(head.name);
  expect(head.background).toBe("rgba(0, 0, 0, 0)");
  expect(head.decoration).toBe("none");

  // 触发范围是整行组头：鼠标停在右侧「+」区（不在 .group-toggle 内）时三者同样提亮。
  await page.mouse.move(2, 2);
  const readHead = (): Promise<{ name: string | null; icon: string | null; chev: string | null; toggleHovered: boolean; background: string; decoration: string }> =>
    group.locator(".group-head").first().evaluate((node) => {
      const read = (selector: string) => {
        const element = node.querySelector<HTMLElement>(selector);
        return element === null ? null : getComputedStyle(element).color;
      };
      const toggle = node.querySelector<HTMLElement>(".group-toggle");
      const head = getComputedStyle(node);
      return {
        name: read(".group-name"),
        icon: read(".group-icon"),
        chev: read(".group-chev"),
        toggleHovered: toggle?.matches(":hover") ?? false,
        background: head.backgroundColor,
        decoration: toggle === null ? "none" : getComputedStyle(toggle).textDecorationLine,
      };
    });
  const idle = await readHead();
  await plus.hover();
  const fromActions = await readHead();
  const primary = await page.evaluate(() => {
    const raw = getComputedStyle(document.documentElement).getPropertyValue("--label-primary").trim();
    return `rgb(${raw.split(/\s+/).join(", ")})`;
  });
  expect(idle.name).not.toBe(primary); // 静置不是提亮色，判据在修复前为红
  expect(fromActions.toggleHovered).toBe(false); // 指针确实不在按钮上
  expect(fromActions.name).toBe(primary);
  expect(fromActions.icon).toBe(primary);
  expect(fromActions.chev).toBe(primary);
  expect(fromActions.background).toBe("rgba(0, 0, 0, 0)");
  expect(fromActions.decoration).toBe("none");

  await shot(page, OUT, `c16-sidebar-1440.png`);

  // 720：左栏是覆盖层，展开后再截侧栏。
  await page.setViewportSize({ width: 720, height: 800 });
  await page.getByTestId("sidebar-toggle").click();
  await expect(page.getByTestId("session-sidebar")).toHaveAttribute("data-open", "true");
  await shot(page, OUT, `c16-sidebar-720.png`);
});
