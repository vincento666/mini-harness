import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { expandTurns, revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/interaction-summary-collapse";
const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  fixture: string,
): Promise<{ sessionId: string; workspace: string }> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return { sessionId: body.session_id, workspace };
}

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

async function send(page: Page, text: string): Promise<void> {
  await page.getByTestId("composer-input").fill(text);
  await page.getByTestId("composer-send").click();
}

/** 宽度两档各拍一张：需求要 1440 与 720。 */
async function shoot(page: Page, name: string): Promise<void> {
  for (const width of [1440, 720]) {
    await page.setViewportSize({ width, height: 900 });
    await page.screenshot({ path: `${OUT}/${name}-${width}.png` });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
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

test("进行中只留预览行、结束后轮标题折叠，展开后过程行直接出现", async ({ page, request }) => {
  mkdirSync(OUT, { recursive: true });
  const { sessionId } = await seed(request, "ws-v5-interaction", "e2e/fixtures/v5-interaction.json");
  await open(page, sessionId);
  await send(page, "帮我读笔记并写一份摘要");

  // 运行中：轮标题直接写当前动作，画布上没有交互总标题，行尾也没有统计。
  // 轮结束后 data-state 会变 done，过程内容仍在这块轮容器里。
  const block = page.getByTestId("turn-block").last();
  await expect(
    page.locator('[data-testid="turn-block"][data-state="running"]').last(),
  ).toBeAttached({ timeout: 15_000 });
  const turn = page.getByTestId("turn-group").last();
  await expect(turn).toHaveAttribute("data-running", "true");
  await expect(page.getByTestId("turn-group-title")).toHaveText(/^正在/, {
    timeout: 15_000,
  });
  await expect(turn).toHaveText(/^正在/);
  for (const id of [
    "interaction-group",
    "interaction-title",
    "interaction-elapsed",
    "interaction-rate",
    "interaction-metrics",
    "turn-group-meta",
  ]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }

  // 运行中手动开合轮标题：只影响过程行，正文始终留在画布上。唯一可点区域是标题文字。
  const titleToggle = turn.getByTestId("turn-title-button");
  await titleToggle.click();
  await expect(turn).toHaveAttribute("data-open", "true");
  await titleToggle.click();
  await expect(turn).toHaveAttribute("data-open", "false");
  await expect(page.locator('[role="region"] [data-testid="message-row"]')).toHaveCount(0);

  // 折叠的轮只留一行正在跑的动作（预览）。
  const preview = page.getByTestId("turn-preview");
  await expect(preview).toHaveCount(1);
  // 过程行只说具体动作：bash · 命令，不重复相位词、也不扫光。
  const runningAction = preview.getByTestId("tool-row-title");
  await expect(runningAction).toContainText("bash", { timeout: 15_000 });
  await expect(runningAction).not.toContainText("正在");
  await expect(runningAction.locator(".status-shimmer")).toHaveCount(0);
  // 折叠的轮不在 DOM 里放其余过程行：预览是唯一一条动作行。
  await expect(page.getByTestId("tool-row")).toHaveCount(1);
  await shoot(page, "01-running");

  // 轮结束：默认仍折叠，标题换成事件语义聚合。
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 30_000 });
  await expect(turn).toHaveAttribute("data-running", "false", { timeout: 10_000 });
  await expect(turn).toHaveAttribute("data-open", "false");
  await expect(page.getByTestId("turn-group-title")).toHaveText(
    "已读取文件、已写入文件和已执行命令",
  );
  // 按钮里只有标题：没有用时、速率、轮数/步数/次数。
  await expect(turn).toHaveText("已读取文件、已写入文件和已执行命令");
  await expect(page.getByTestId("turn-preview")).toHaveCount(0);
  const summary = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
  await expect(summary).toContainText("读完了，也写好了摘要。");
  // 中间正文不再收进总标题：与最终正文同为画布同级消息行，不进任何过程容器。
  await expect(
    page.locator('[data-testid="message-row"]').filter({ hasText: "先看一下现有笔记" }),
  ).toHaveCount(1);
  await expect(page.locator('[data-testid="turn-block"] [data-testid="message-row"]')).toHaveCount(0);
  // 本轮改过的文件汇总在正文末尾的卡片上。
  await expect(page.getByTestId("file-summary-card")).toContainText("已编辑 1 个文件");
  await shoot(page, "02-done-collapsed");

  // 键盘可达：焦点在轮标题文字按钮上按 Enter 展开。
  await titleToggle.focus();
  await page.keyboard.press("Enter");
  await expect(titleToggle).toHaveAttribute("aria-expanded", "true");

  // 展开后三条过程行按时间顺序直接出现，中间没有 step 层。
  await expect(page.getByTestId("tool-row")).toHaveCount(3);
  expect(
    await block.locator('[role="region"]').evaluate((body) =>
      Array.from(body.children).map((child) => child.getAttribute("data-testid") ?? ""),
    ),
  ).toEqual(["turn-stats", "tool-row", "tool-row", "tool-row"]);
  expect(
    await page
      .getByTestId("tool-row-title")
      .evaluateAll((nodes) => nodes.map((node) => node.textContent)),
  ).toEqual(["notes.txt", "bash · sleep 3", "summary.md"]);
  for (const id of ["step-group", "step-title", "step-block", "step-meta"]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }
  await expect(page.locator('[role="region"] [data-testid="message-row"]')).toHaveCount(0);
  await shoot(page, "03-header-expanded");
});

test("goal 续轮：一次交互两个 kernel turn，目标轮用单独分隔线", async ({ page, request }) => {
  mkdirSync(OUT, { recursive: true });
  const { sessionId } = await seed(request, "ws-v5-goal", "e2e/fixtures/s2-goal.json");
  const sent = await request.post(`/api/sessions/${sessionId}/messages`, {
    headers: HEADERS,
    data: { content: "开始" },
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

  await open(page, sessionId);

  const turn = page.getByTestId("turn-group").last();
  await expect(turn).toHaveAttribute("data-running", "false");
  // 最终总结是画布同级正文。
  await expect(
    page.locator('[data-testid="message-row"][data-role="assistant"]').last(),
  ).toContainText("目标轮一完成。");
  // goal 注入的 user/message 不是用户发言：不出气泡，只有目标轮分隔线。
  await expect(page.locator('[data-testid="message-row"][data-role="user"]')).toHaveCount(1);

  // 只有带工具的那一轮画折叠行，纯正文轮不画；轮标题不挂统计。
  await expect(page.getByTestId("turn-group")).toHaveCount(1);
  await expect(page.getByTestId("interaction-metric-turns")).toHaveCount(0);
  await expect(page.getByTestId("interaction-metrics")).toHaveCount(0);
  await expandTurns(page);
  await expect(turn).toHaveAttribute("data-open", "true");
  await expect(turn).toHaveText("已更新计划");
  const divider = page.getByTestId("turn-round-divider");
  await expect(divider).toHaveText("[目标轮 1/1]");
  // 轮标题展开即见该轮的过程行（没有 step 层）。
  await expect(page.getByTestId("tool-row").first()).toContainText("create_goal");
});
