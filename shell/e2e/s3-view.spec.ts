import { expect, test, type Page } from "@playwright/test";
import { revealAll } from "./reveal";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const SESSION_ID = "0123456789abcdef0123456789abcdef";

const SETTINGS = {
  profiles: [
    {
      name: "验证端点 qwen",
      provider: "openrouter",
      model: "qwen/q",
      base_url: "https://openrouter.ai/api/v1",
      api_key_env: "OPENROUTER_API_KEY",
      proxy: "",
    },
  ],
  defaults: { preset: "readonly", max_steps: 8, window: 128000, reserve: 8192, workspace: "/w" },
  display: { theme: "system", showCodes: false },
};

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
  await expect(page.getByTestId("message-row").first()).toBeVisible();
}

test("S3 只读会话：记忆、计量、压缩、context、轨迹与回放", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));

  await openSession(page);

  // 记忆徽标：按最新 memory/loaded 计数 topic，展开列出。
  await expect(page.getByTestId("memory-badge")).toBeVisible();
  await page.getByTestId("memory-toggle").click();
  await expect(page.getByTestId("memory-scope")).toContainText("2 个 topic");
  await expect(page.getByTestId("memory-topic")).toHaveCount(2);

  // 计量四桶与窗口阈值（960/1000 -> 红色 + 超窗风险）：统计行只留文字，四桶与占用条进账单。
  await expect(page.getByTestId("usage-occupancy-percent")).toHaveAttribute("data-level", "red");
  await expect(page.getByTestId("occupancy-risk")).toContainText("超窗风险");
  await expect(page.getByTestId("usage-occupancy")).toHaveCount(0);
  await expect(page.getByTestId("usage-input")).toHaveCount(0);
  await page.getByTestId("usage-toggle").click();
  await expect(page.getByTestId("usage-bill")).toBeVisible();
  await expect(page.getByTestId("usage-input")).toHaveText("200");
  await expect(page.getByTestId("usage-cache-read")).toHaveText("700");
  await expect(page.getByTestId("usage-output")).toHaveText("60");
  await expect(page.getByTestId("usage-occupancy")).toHaveAttribute("data-level", "red");
  expect(await page.getByTestId("reserve-line").getAttribute("style")).toContain("10%");
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("usage-bill")).toHaveCount(0);

  // 压缩行不替换 transcript，可展开摘要；context 为专用横幅且无通用 error-row。
  await expect(page.getByTestId("compaction-row")).toBeVisible();
  await expect(page.getByTestId("compaction-header")).toContainText("6 条");
  await expect(page.getByTestId("compaction-header")).toContainText("1000 → 220 token");
  await page.getByTestId("compaction-header").click();
  await expect(page.getByTestId("compaction-summary")).toContainText("压缩摘要正文");
  await expect(page.getByTestId("context-banner")).toContainText("上下文超出窗口预算");
  await expect(page.getByTestId("error-row")).toHaveCount(0);

  // 轨迹：chips、五种角色、工具行内联与右栏详情。
  await page.getByTestId("view-trajectory").click();
  await expect(page.getByTestId("chip-turns")).toContainText("2");
  await expect(page.getByTestId("chip-steps")).toContainText("2");
  await expect(page.getByTestId("chip-tools")).toContainText("1");
  for (const role of ["SYSTEM", "CONTEXT", "USER", "ASSISTANT", "TOOL"]) {
    await expect(page.locator(`[data-role="${role}"]`).first()).toBeVisible();
  }
  await page.getByTestId("trajectory-tool").click();
  await expect(page.getByTestId("tool-detail")).toBeVisible();
  await expect(page.getByTestId("tool-detail")).toContainText("read");

  // 回放：按节拍推进，可停止并恢复完整投影。
  await page.getByTestId("replay-start").click();
  await expect(page.getByTestId("replay-cursor")).toBeVisible();
  await expect(page.getByTestId("replay-stop")).toBeVisible();
  await page.getByTestId("replay-stop").click();
  await expect(page.getByTestId("replay-cursor")).toHaveCount(0);
  await page.getByTestId("view-conversation").click();
  await expect(page.getByTestId("message-row").filter({ hasText: "看完了" })).toBeVisible();

  // 徽标/计量只读回放，不请求 /artifacts。
  expect(requests.filter((url) => url.includes("/artifacts"))).toEqual([]);
});

test("S3 设置预填与主题切换零主题请求", async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [SETTINGS_KEY, JSON.stringify(SETTINGS)] as const,
  );
  await page.goto("/");

  // 新建面板从设置预填。
  await page.getByTestId("new-session-custom").click();
  await expect(page.getByTestId("field-provider")).toHaveValue("openrouter");
  await expect(page.getByTestId("field-model")).toHaveValue("qwen/q");
  await expect(page.getByTestId("field-api_key_env")).toHaveValue("OPENROUTER_API_KEY");
  await expect(page.getByTestId("field-window")).toHaveValue("128000");
  await expect(page.getByTestId("preset-readonly")).toHaveAttribute("data-active", "true");
  // 自定义新建在浮窗里：先关掉，遮罩会拦住后续点击。
  await page.getByTestId("dialog-close").click();
  await expect(page.getByTestId("new-session-dialog")).toHaveCount(0);

  // 主题切换只改根属性与 CSS 变量，不产生主题请求；「自动折叠」开关与偏好键已退役。
  const during: string[] = [];
  page.on("request", (request) => during.push(request.url()));
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("display-auto-collapse")).toHaveCount(0);
  await page.getByTestId("display-theme").selectOption("dark");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const dark = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  await page.getByTestId("display-theme").selectOption("light");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  const light = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(dark).not.toBe(light);
  const stored = await page.evaluate(() => localStorage.getItem("shell:settings:1"));
  expect(stored).not.toContain("autoCollapse");
  // 暗色画布取 DSH 蓝灰 #151517（审计 P0，2026-12-16），不再是纯灰 #0a0a0a。
  expect(dark).toBe("rgb(21, 21, 23)");
  expect(light).toBe("rgb(255, 255, 255)");
  expect(during.filter((url) => url.includes("/api/") && !url.includes("/api/sessions"))).toEqual([]);
});
