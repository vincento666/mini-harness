import { expect, test, type Page } from "@playwright/test";
import { mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { bumpItemOnDisk, resetWorkbenchFixture, WORKBENCH_ROOT } from "./fixtures/schedule-fusion";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const AUTH = { Authorization: `Bearer ${WEB_TOKEN}` };
const SCREENSHOT_DIR = fileURLToPath(new URL("../../docs/verification/schedule-fusion-screenshots", import.meta.url));

test.skip(
  process.env.SCHEDULE_FUSION_SUITE !== "1",
  "独立日程融合验收套件：cd shell && npx playwright test --config=e2e/playwright.schedule.config.ts",
);

async function openSchedule(page: Page): Promise<void> {
  await page.goto("/");
  await page.getByTestId("schedule-open").click();
  await expect(page.getByTestId("schedule-main")).toBeVisible();
  await expect(page.getByTestId("schedule-pane")).toBeVisible();
  await expect(page.getByTestId("right-tab-schedule")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("schedule-item-P1")).toBeVisible();
}

/** 1440×900 实拍并回读 PNG 头，钉住尺寸不是口头约定。 */
async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const file = join(SCREENSHOT_DIR, name);
  await page.screenshot({ path: file, fullPage: false });
  const png = readFileSync(file);
  expect(png.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1440, 900]);
}

test.beforeEach(async ({ page }) => {
  resetWorkbenchFixture();
  await page.addInitScript(([key, value]) => localStorage.setItem(key, value), [TOKEN_KEY, WEB_TOKEN] as const);
});

test("全链路：入口→助手→五视图→范围过滤→检查器写入→409→SSE→撤销", async ({ page, request }) => {
  await openSchedule(page);
  // 矩阵固定渲染 rangeStart 起 28 天；默认范围「个人」只出个人项。
  await expect(page.locator('[data-testid^="matrix-day-"]')).toHaveCount(28);
  await expect(page.getByTestId("matrix-day-2026-12-25")).toContainText("今");
  await expect(page.getByTestId("schedule-item-P2")).toBeVisible();
  await expect(page.getByTestId("schedule-item-R1")).toHaveAttribute("data-kind", "review");
  await expect(page.getByTestId("schedule-item-R1")).toContainText("验收 · 周报验收");
  await expect(page.getByTestId("schedule-item-A1")).toHaveCount(0);
  await shot(page, "01-assistant-matrix.png");

  // 五视图 + 日历月/周/时间线三子模式，逐张 1440×900 截图。
  await page.getByTestId("schedule-view-calendar").click();
  await expect(page.getByTestId("schedule-calendar-month")).toBeVisible();
  await shot(page, "02-calendar-month.png");
  await page.getByTestId("schedule-cal-week").click();
  await expect(page.getByTestId("schedule-calendar-week")).toBeVisible();
  await shot(page, "03-calendar-week.png");
  await page.getByTestId("schedule-cal-timeline").click();
  await expect(page.getByTestId("schedule-calendar-timeline")).toBeVisible();
  await shot(page, "04-calendar-timeline.png");
  await page.getByTestId("schedule-view-gantt").click();
  await expect(page.getByTestId("gantt-row-P1")).toBeVisible();
  await shot(page, "05-gantt.png");
  await page.getByTestId("schedule-view-table").click();
  await expect(page.getByTestId("schedule-table")).toBeVisible();
  await shot(page, "06-table.png");
  await page.getByTestId("schedule-view-board").click();
  await expect(page.getByTestId("board-col-todo")).toContainText("撰写周报");
  await shot(page, "07-board.png");

  // 个人 / 团队 / 全部过滤。
  await page.getByTestId("schedule-view-table").click();
  await expect(page.getByTestId("schedule-row-P1")).toBeVisible();
  await expect(page.getByTestId("schedule-row-R1")).toContainText("验收块");
  await expect(page.getByTestId("schedule-row-U1")).toContainText("待排期");
  await expect(page.getByTestId("schedule-row-A1")).toHaveCount(0);
  await page.getByTestId("schedule-scope-team").click();
  await expect(page.getByTestId("schedule-scope-team")).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("schedule-row-A1")).toBeVisible();
  await expect(page.getByTestId("schedule-row-P1")).toHaveCount(0);
  await page.getByTestId("schedule-scope-all").click();
  await expect(page.getByTestId("schedule-row-P1")).toBeVisible();
  await expect(page.getByTestId("schedule-row-A1")).toBeVisible();
  await page.getByTestId("schedule-scope-mine").click();
  await expect(page.getByTestId("schedule-row-P1")).toBeVisible();
  await expect(page.getByTestId("schedule-row-A1")).toHaveCount(0);

  // 检查器写入：PUT 带 expectedVersion=1。
  await page.getByTestId("schedule-row-P1").click();
  await expect(page.getByTestId("schedule-inspector")).toBeVisible();
  const title = page.getByTestId("inspector-title");
  await expect(title).toHaveValue("撰写周报");
  const putP1 = () => page.waitForResponse((r) => r.url().endsWith("/api/schedule/items/P1") && r.request().method() === "PUT");
  const editResponse = putP1();
  await title.fill("撰写周报（已改）");
  await title.blur();
  const edited = await editResponse;
  expect(edited.status()).toBe(200);
  expect(edited.request().postDataJSON()).toMatchObject({ title: "撰写周报（已改）", expectedVersion: 1 });
  await expect(page.getByTestId("schedule-row-P1")).toContainText("撰写周报（已改）");

  // 真实 409：进程外把磁盘版本推到 3（不广播 SSE），界面仍持 v2。
  bumpItemOnDisk(WORKBENCH_ROOT, "P1", { title: "外部修改" });
  await title.fill("冲突编辑");
  const conflictResponse = putP1();
  await title.blur();
  expect((await conflictResponse).status()).toBe(409);
  await expect(page.getByTestId("schedule-error")).toContainText("SCHEDULE_VERSION_CONFLICT");
  await expect(page.getByTestId("schedule-error")).toContainText("expected 2, found 3");
  await expect(title).toHaveValue("冲突编辑");
  await expect(page.getByTestId("schedule-row-P1")).toContainText("撰写周报（已改）");
  await expect(page.getByTestId("schedule-row-P1")).not.toContainText("外部修改");

  // SSE 即时刷新：经 web 代理写 workbench，界面无需刷新即更新到 v4 标题。
  const live = await request.put("/api/schedule/items/P1", { headers: AUTH, data: { title: "SSE 即时刷新" } });
  expect(live.status()).toBe(200);
  await expect(page.getByTestId("schedule-row-P1")).toContainText("SSE 即时刷新", { timeout: 15_000 });
  await expect(title).toHaveValue("SSE 即时刷新");

  // 撤销：逆写带当前 expectedVersion=4，标题回到写前值并清错误。
  const undoResponse = putP1();
  await page.getByTestId("schedule-undo").click();
  expect((await undoResponse).status()).toBe(200);
  await expect(page.getByTestId("schedule-row-P1")).toContainText("撰写周报");
  await expect(title).toHaveValue("撰写周报");
  await expect(page.getByTestId("schedule-error")).toHaveCount(0);
  await expect(page.getByTestId("schedule-undo")).toBeDisabled();
  const persistedResponse = await request.get("/api/schedule/items/P1", { headers: AUTH });
  expect(persistedResponse.status()).toBe(200);
  const persisted = (await persistedResponse.json()) as { item: { title: string; version: number } };
  expect(persisted.item).toMatchObject({ title: "撰写周报", version: 5 });
});

test("收件箱只有待排期区：没有待确认区，也不请求 proposals", async ({ page }) => {
  const proposalRequests: string[] = [];
  page.on("request", (request) => { if (request.url().includes("/api/schedule/proposals")) proposalRequests.push(request.url()); });
  await openSchedule(page);
  await page.getByTestId("schedule-inbox").click();
  await expect(page.getByTestId("schedule-inbox-pop")).toBeVisible();
  await expect(page.getByTestId("inbox-item-U1")).toBeVisible();
  await expect(page.locator('[data-testid^="pending-"]')).toHaveCount(0);
  await expect(page.getByText("待确认", { exact: true })).toHaveCount(0);
  await shot(page, "08-inbox-scheduled-only.png");
  expect(proposalRequests).toEqual([]);
});
