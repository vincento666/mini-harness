import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { expandSteps, revealAll } from "./reveal";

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

test("进行中 steps 折叠只留动作、结束自动收起、展开顺序与指标", async ({ page, request }) => {
  mkdirSync(OUT, { recursive: true });
  const { sessionId } = await seed(request, "ws-v5-interaction", "e2e/fixtures/v5-interaction.json");
  await open(page, sessionId);
  await send(page, "帮我读笔记并写一份摘要");

  const interaction = page.getByTestId("interaction-group").last();
  await expect(interaction).toHaveAttribute("data-state", "running", { timeout: 15_000 });
  // 运行中不再另起「执行中」一行：总标题直接写当前动作，秒数在同一行右侧。
  await expect(interaction.getByTestId("interaction-title")).toHaveText(/^正在/, {
    timeout: 15_000,
  });
  await expect(interaction.getByTestId("interaction-elapsed")).toHaveText(/^\d+s$/);
  await expect(interaction.getByTestId("turn-group")).toHaveCount(0);

  // UAT-B4：运行中手动开合过总标题，收口后仍然自动收起（手动「看一眼」不算定调）。
  await interaction.getByTestId("interaction-title").click();
  await expect(interaction.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  await interaction.getByTestId("interaction-title").click();
  await expect(interaction.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "true",
  );

  // 进行中：总标题展开，收起的过程只留一行正在跑的动作（不再有轮标题）。
  const preview = interaction.getByTestId("turn-preview");
  await expect(preview).toHaveCount(1);
  // 步骤行只说具体动作：bash · 命令，不重复相位词、也不扫光。
  const runningAction = preview.getByTestId("tool-row-title");
  await expect(runningAction).toContainText("bash", { timeout: 15_000 });
  await expect(runningAction).not.toContainText("正在");
  await expect(runningAction.locator(".status-shimmer")).toHaveCount(0);
  // 折叠的 step 不在 DOM 里：预览是唯一一条动作行。
  await expect(interaction.getByTestId("tool-row")).toHaveCount(1);
  await shoot(page, "01-running");

  // 交互结束：等 500ms grace 后总标题自动收起，最终总结正文留在外面。
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 30_000 });
  await expect(interaction).toHaveAttribute("data-state", "done", { timeout: 10_000 });
  await expect(interaction.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "false",
    { timeout: 10_000 },
  );
  await expect(interaction.getByTestId("turn-group")).toHaveCount(0);
  const summary = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
  await expect(summary).toContainText("读完了，也写好了摘要。");
  // 中间过程正文收进总标题，不出来抢注意力。
  await expect(page.locator('[data-testid="message-row"]').filter({ hasText: "先看一下现有笔记" })).toHaveCount(0);

  // 收起态就是一行内联文字（「已完成，用时 …」+ 工具/文件统计 + 箭头）：图标不露。
  await expect(interaction.getByTestId("interaction-title")).toHaveText(/^已完成，用时 .+$/);
  await expect(interaction.getByTestId("interaction-mark")).toBeHidden();
  await expect(interaction.getByTestId("interaction-metrics")).toBeVisible();
  await expect(interaction.getByTestId("interaction-metric-toolCalls")).toHaveText("3 次工具调用");
  await expect(interaction.getByTestId("interaction-metric-files")).toHaveText("1 个文件");
  await expect(interaction.getByTestId("interaction-metric-turns")).toHaveCount(0);
  await expect(interaction.getByTestId("interaction-metric-io")).toHaveCount(0);
  await shoot(page, "02-done-collapsed");

  // 键盘可达：焦点在总标题按钮上按 Enter 展开。
  await interaction.getByTestId("interaction-title").focus();
  await page.keyboard.press("Enter");
  await expect(interaction.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "true",
  );

  // 指标按 kernel 事件算：1 轮、4 步、3 次工具调用、1 个文件、读 1 写 1 命令 1。
  await expect(interaction.getByTestId("interaction-metrics")).toBeVisible();
  await expect(interaction.getByTestId("interaction-metric-turns")).toHaveText("1 轮");
  await expect(interaction.getByTestId("interaction-metric-steps")).toHaveText("4 步");
  await expect(interaction.getByTestId("interaction-metric-toolCalls")).toHaveText("3 次工具调用");
  await expect(interaction.getByTestId("interaction-metric-files")).toHaveText("1 个文件");
  await expect(interaction.getByTestId("interaction-metric-io")).toHaveText("读 1 · 写 1 · 命令 1");

  // 展开后按时间顺序：轮标题在前，过程正文紧随其后。
  const bodyOrder = await interaction.locator('[role="region"]').evaluate((body) =>
    Array.from(body.children)
      .map((child) => child.getAttribute("data-testid") ?? "")
      .filter((id) => id === "turn-block" || id === "message-row"),
  );
  expect(bodyOrder).toEqual(["turn-block", "message-row"]);
  await expect(interaction.getByTestId("message-row")).toContainText("先看一下现有笔记。");
  await shoot(page, "03-header-expanded");

  // 轮标题再展开才看到该轮的 step；step 自己默认折叠。
  await interaction.getByTestId("turn-group-title").last().click();
  await expect(interaction.getByTestId("turn-group")).toHaveAttribute("data-open", "true");
  await expect(interaction.getByTestId("step-group")).toHaveCount(4);
  await expect(interaction.getByTestId("step-title").first()).toHaveText("步骤 1");
  await expect(interaction.getByTestId("step-title").first()).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  await expect(interaction.getByTestId("tool-row")).toHaveCount(0);
  await shoot(page, "04-turn-expanded");

  // 步骤展开：动作行归到对应 step 下，三个工具分别落在前三步。
  await expandSteps(page);
  await expect(interaction.getByTestId("step-group").first()).toHaveAttribute(
    "data-open",
    "true",
  );
  await expect(interaction.getByTestId("tool-row")).toHaveCount(3);
  const stepOne = interaction.getByTestId("step-block").first();
  await expect(stepOne.getByTestId("step-meta")).toHaveText("1 个工具 · 有正文");
  await expect(stepOne.getByTestId("tool-row")).toHaveCount(1);
  await expect(interaction.getByTestId("step-block").last().getByTestId("step-meta")).toHaveText(
    "有正文",
  );
  await shoot(page, "05-step-expanded");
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

  const interaction = page.getByTestId("interaction-group").last();
  await expect(interaction).toHaveAttribute("data-state", "done");
  // 最终总结是最后一个 step 的正文，与总标题同级。
  await expect(
    page.locator('[data-testid="message-row"][data-role="assistant"]').last(),
  ).toContainText("目标轮一完成。");
  // goal 注入的 user/message 不是用户发言：不出气泡，只有目标轮分隔线。
  await expect(page.locator('[data-testid="message-row"][data-role="user"]')).toHaveCount(1);

  // 收起态只给工具/文件两项，轮数在展开后看。
  await expect(interaction.getByTestId("interaction-metric-turns")).toHaveCount(0);
  await interaction.getByTestId("interaction-title").click();
  await expect(interaction.getByTestId("interaction-metric-turns")).toHaveText("2 轮");
  await expect(interaction.getByTestId("turn-group")).toHaveCount(2);
  const divider = interaction.getByTestId("turn-round-divider");
  await expect(divider).toHaveText("[目标轮 1/1]");
  // 轮标题展开 → 该轮 step。
  await interaction.getByTestId("turn-group-title").first().click();
  await expandSteps(page);
  await expect(interaction.getByTestId("tool-row").first()).toContainText("create_goal");
});
