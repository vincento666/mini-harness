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
): Promise<{ sessionId: string; workspace: string }> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  const { mkdirSync } = await import("node:fs");
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return { sessionId: body.session_id, workspace };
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
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("S2 工作台全链路：Todo、Diff、围栏、工件、内链、右栏与 @", async ({ page, request }) => {
  const { sessionId, workspace } = await seed(request, "ws-s2-workbench", "e2e/fixtures/s2-workbench.json");
  const { writeFileSync } = await import("node:fs");
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  await runTurn(request, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  // Todo：整表替换后的计数与状态形状。
  const dock = page.getByTestId("todo-dock");
  await expect(dock).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("todo-dock-summary")).toHaveText("1 完成 · 1 进行中 · 1 待办");
  await page.getByTestId("todo-dock-toggle").click();
  await expect(page.getByTestId("todo-item")).toHaveCount(3);
  await expect(page.getByLabel("已完成")).toHaveCount(1);

  // 交付物卡片放在总结正文末尾（UAT-B12b）：交互收起时也看得见，不贴轮次事件。
  await expect(page.getByTestId("artifact-card")).toContainText("报告");

  // 展开交互总标题：工具行在里面（工件卡已不在容器里）。
  await expandInteractions(page);

  // 围栏教学卡与工件卡：不出现全局 error-row，也不替换工具卡。
  await expect(page.getByTestId("artifact-card")).toContainText("报告");

  // 展开轮父行后看到 write/edit 工具行与真实 +n −n（动作行在步骤里，步骤默认折叠）。
  await page.getByTestId("turn-group").last().locator("button[aria-expanded]").click();
  await expandSteps(page);
  const editRow = page.getByTestId("tool-row").filter({ hasText: "edit" }).last();
  await expect(editRow).toContainText("+1 −1");
  await editRow.getByTestId("tool-view-changes").click();

  // 代码变更三层视图。
  await expect(page.getByTestId("code-changes")).toBeVisible();
  await expect(page.getByTestId("code-changes-blind")).toContainText("bash 修改不计入变更统计");
  const notesFile = page.getByTestId("change-file").filter({ hasText: "notes.txt" });
  await notesFile.click();
  await expect(page.locator('[data-testid="diff-row"][data-type="del"]')).toContainText("two");
  await expect(page.locator('[data-testid="diff-row"][data-type="add"]')).toContainText("TWO");

  // 工件卡 → 工件页读取源码。
  await page.getByTestId("artifact-card").click();
  await expect(page.getByTestId("right-tab-artifact")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("file-viewer")).toContainText("# 报告");

  // 内链 → 文件页。
  await page.getByTestId("internal-link").click();
  await expect(page.getByTestId("right-tab-file")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("file-viewer")).toContainText("# 报告");

  // 第二轮回放越界写：围栏教学卡与工具卡共存，不弹全局 error-row。
  await page.getByTestId("composer-input").fill("演示越界");
  await page.getByTestId("composer-send").click();
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 20_000 });
  await expandInteractions(page);
  await expect(page.getByTestId("turn-group")).toHaveCount(2, { timeout: 15_000 });
  await page.getByTestId("turn-group").last().locator("button[aria-expanded]").click();
  await expandSteps(page);
  await expect(page.getByTestId("fence-card")).toContainText("只能读写会话工作区内的路径", {
    timeout: 15_000,
  });
  await expect(page.getByTestId("error-row")).toHaveCount(0);

  // 右栏展开态按会话持久化：刷新后仍展开。
  await page.reload();
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");

  // @ 只弹说明，不发起请求。
  const requests: string[] = [];
  page.on("request", (sent) => requests.push(new URL(sent.url()).pathname));
  await page.getByTestId("composer-input").fill("@");
  await expect(page.getByTestId("at-hint")).toContainText("输入工作区内相对路径，模型会读取该文件");
  await page.waitForTimeout(300);
  expect(requests.filter((path) => path.includes("artifacts") || path.includes("projections"))).toEqual([]);

  // 已结束会话打开即自动恢复：durable 帧仍重建工件卡与围栏，composer 恢复可用。
  // DELETE 只结束会话；自动恢复会重新注册活句柄，故仍留在 active 里由 afterEach 收尾。
  await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS });
  await page.reload();
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("composer-input")).toBeEnabled({ timeout: 15_000 });
  await expect(page.getByTestId("composer-ended")).toHaveCount(0);
  await expect(page.getByTestId("composer-resume")).toHaveCount(0);
  await expect(page.getByTestId("readonly-badge")).toHaveCount(0);
  // 工件卡在总结末尾，收起态也随正文可见；围栏卡仍随所属那一轮收在总标题里。
  await expect(page.getByTestId("artifact-card")).toContainText("报告");
  await expandInteractions(page);
  await page.getByTestId("turn-group").last().locator("button[aria-expanded]").click();
  await expandSteps(page);
  await expect(page.getByTestId("fence-card")).toContainText("只能读写会话工作区内的路径");
});

test("S2 目标轮次：分隔线、进度与用尽横幅", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-s2-goal", "e2e/fixtures/s2-goal.json");
  await runTurn(request, sessionId);

  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();

  await page.getByTestId("right-rail-toggle").click();
  await expect(page.getByTestId("goal-summary")).toContainText("把目标轮跑完");
  await expect(page.getByTestId("goal-progress")).toHaveText("1/1");

  await expandInteractions(page);
  // goal round 与 kernel turn 是两个层次：分隔线写「目标轮」，不写「轮」。
  await expect(page.getByTestId("turn-round-divider").last()).toContainText("[目标轮 1/1]");
  await expect(page.getByTestId("goal-banner")).toContainText("已用尽");
  // goal 轮不冒充用户气泡。
  await expect(page.getByTestId("message-row").filter({ hasText: "<goal_round>" })).toHaveCount(0);
});
