import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SESSION_ID = "fedcba9876543210fedcba9876543210";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

async function openSession(page: Page): Promise<void> {
  // 静态夹具工作区不存在：固定自动恢复失败并回退历史，避免真实 /resume 占宿主限流额度。
  await page.route(`**/api/sessions/${SESSION_ID}/resume`, async (route) => {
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
  await page.getByTestId(`session-item-${SESSION_ID}`).click();
  await expect(page.getByTestId("usage-tpot")).toBeVisible();
}

test("S5 管账：会话均值速率、占用三元组、按轮账单、CSV 与事件日志", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));

  await openSession(page);

  // 底部是整段会话的总平均：(20 + 10) tok ÷ (7s + 4s) ≈ 3 tok/s。
  await expect(page.getByTestId("usage-tpot")).toHaveText("TPOT 3 tok/s");
  await expect(page.getByTestId("usage-tpot")).toHaveAttribute("data-state", "settled");
  // TTFT 是请求到首个 assistant chunk 的均值：两轮分别 1s 与 3s，均值 2.0 s。
  await expect(page.getByTestId("usage-ttft")).toHaveText("TTFT 2.0 s");
  await expect(page.getByTestId("usage-ttft")).toHaveAttribute("data-state", "settled");
  // 两条指标合成一组：只用一个左侧图标，右侧同一行 TPOT · TTFT，分隔符与其余组一致。
  const metrics = page.getByTestId("usage-group-metrics");
  await expect(metrics.locator("svg")).toHaveCount(1);
  await expect(metrics.locator(".sep")).toHaveCount(1);
  await expect(metrics.locator(".sep")).toHaveText("·");
  await expect(metrics).not.toContainText(/[\u4e00-\u9fff]/);
  // 几何在同一帧内取快照，避免跨调用期间状态栏动画造成抖动。
  const geo = await metrics.evaluate((el) => {
    const rect = (testId: string) => {
      const node = document.querySelector(`[data-testid="${testId}"]`);
      if (node === null) return null;
      const box = node.getBoundingClientRect();
      return { x: box.x, y: box.y, height: box.height };
    };
    return {
      group: (() => {
        const box = el.getBoundingClientRect();
        return { x: box.x, y: box.y, height: box.height };
      })(),
      speed: rect("usage-group-speed"),
      tpot: rect("usage-tpot"),
      ttft: rect("usage-ttft"),
    };
  });
  if (!geo.speed || !geo.tpot || !geo.ttft) throw new Error("统计组未渲染");
  // 同行：两项纵向起点一致、TTFT 在 TPOT 右侧。
  expect(Math.abs(geo.tpot.y - geo.ttft.y)).toBeLessThan(1);
  expect(geo.ttft.x).toBeGreaterThan(geo.tpot.x);
  // 高度回到单行：与状态栏其余组同高，不再因两行撑高。
  expect(Math.abs(geo.group.height - geo.speed.height)).toBeLessThan(1);
  // 统计行只留文字：占用百分比在统计行，占用条与 title 三元组在账单内。
  await expect(page.getByTestId("usage-occupancy-percent")).toHaveAttribute(
    "title",
    "已用 20 / window 128000 / reserve 8192 token",
  );
  await expect(page.getByTestId("usage-occupancy")).toHaveCount(0);

  await page.getByTestId("usage-toggle").click();
  await expect(page.getByTestId("usage-bill")).toBeVisible();
  await expect(page.getByTestId("usage-occupancy")).toHaveAttribute(
    "title",
    "已用 20 / window 128000 / reserve 8192 token",
  );
  await expect(page.getByTestId("usage-bill-total")).toContainText("输入 30");
  await expect(page.getByTestId("usage-bill-total")).toContainText("输出 30");
  await expect(page.getByTestId("usage-bill-turn")).toHaveCount(2);
  await expect(page.getByTestId("usage-bill-step")).toHaveCount(2);
  await expect(page.getByTestId("usage-bill-incomplete")).toHaveCount(0);

  // CSV：字节级 BOM + 固定八列 + 步→轮→总计；不触发 history/export 请求。
  const beforeCsv = requests.filter((url) => url.includes("/history/events")).length;
  const [csv] = await Promise.all([
    page.waitForEvent("download"),
    page.getByTestId("usage-bill-csv").click(),
  ]);
  expect(csv.suggestedFilename()).toMatch(/^usage-fedcba98-\d{8}\.csv$/);
  const csvPath = await csv.path();
  expect(csvPath).not.toBeNull();
  const csvBytes = await readFile(csvPath as string);
  expect([...csvBytes.subarray(0, 3)]).toEqual([0xef, 0xbb, 0xbf]);
  const csvLines = csvBytes.subarray(3).toString("utf8").split("\n");
  expect(csvLines[0]).toBe("scope,id,index,input_uncached,cache_read,cache_write,output,reasoning");
  expect(csvLines).toHaveLength(1 + 2 + 2 + 1);
  expect(csvLines[csvLines.length - 1]).toBe("total,fedcba9876543210fedcba9876543210,,30,0,0,30,4");
  expect(requests.filter((url) => url.includes("/history/events")).length).toBe(beforeCsv);
  expect(requests.filter((url) => url.includes("/export"))).toEqual([]);

  // 事件日志：走 history 端点一次，行数等于夹具事件数，按 seq 升序。
  const beforeLog = requests.filter((url) => url.includes("/history/events")).length;
  const [log] = await Promise.all([
    page.waitForEvent("download"),
    page.getByTestId("usage-bill-log").click(),
  ]);
  expect(log.suggestedFilename()).toMatch(/^events-fedcba98-\d{8}\.jsonl$/);
  const logPath = await log.path();
  expect(logPath).not.toBeNull();
  const logText = await readFile(logPath as string, "utf8");
  const logLines = logText.trimEnd().split("\n");
  expect(logLines).toHaveLength(24);
  expect(JSON.parse(logLines[0])).toMatchObject({ seq: 0, type: "session/start" });
  expect(JSON.parse(logLines[1])).toMatchObject({ seq: 1, type: "user/message" });
  expect(JSON.parse(logLines[logLines.length - 1])).toMatchObject({ seq: 23, type: "session/end" });
  await expect
    .poll(() => requests.filter((url) => url.includes("/history/events")).length)
    .toBe(beforeLog + 1);

  await page.keyboard.press("Escape");
  await expect(page.getByTestId("usage-bill")).toHaveCount(0);
});
