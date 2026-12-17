import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";

// 反馈弹窗三态截图（1440 / 720）：未配置、已配置、失败。不进默认门禁套件。
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const SHOTS = join(process.cwd(), "..", "docs", "verification", "feedback-token");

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
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [SETTINGS_KEY, JSON.stringify(SETTINGS)] as const,
  );
});

async function openFeedback(page: Page): Promise<void> {
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("feedback-open").click();
  await expect(page.getByTestId("feedback-dialog")).toBeVisible();
}

function forgetToken(): void {
  rmSync(join(process.cwd(), ".e2e-feedback", "home", "feedback-token"), { force: true });
}

function rememberToken(): void {
  const home = join(process.cwd(), ".e2e-feedback", "home");
  mkdirSync(home, { recursive: true });
  writeFileSync(join(home, "feedback-token"), "github_pat_demo\n", { mode: 0o600 });
}

for (const width of [1440, 720]) {
  test(`反馈弹窗三态截图 ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    // 两个宽度在同一个宿主上跑：上一轮留下的 token 会让「未配置」态失真。
    forgetToken();
    await page.goto("/");
    // 窄屏左栏是覆盖层：先点顶栏开关把它放出来，才点得到头像菜单。
    if (!(await page.getByTestId("profile-menu").isVisible())) {
      await page.getByTestId("sidebar-toggle").click();
    }
    await openFeedback(page);
    await page.getByTestId("feedback-body").fill("在 1440 宽下看到的反馈弹窗");
    await page.screenshot({ path: join(SHOTS, `01-unconfigured-${width}.png`) });

    await page.keyboard.press("Escape");
    rememberToken();
    if (!(await page.getByTestId("profile-menu").isVisible())) {
      await page.getByTestId("sidebar-toggle").click();
    }
    await openFeedback(page);
    await expect(page.getByTestId("feedback-token-label")).toContainText("已配置，可替换");
    await page.getByTestId("feedback-body").fill("已经记住 token 的样子");
    await page.screenshot({ path: join(SHOTS, `02-configured-${width}.png`) });

    await page.getByTestId("feedback-token").fill("e2e-bad-token");
    await page.getByTestId("feedback-submit").click();
    await expect(page.getByTestId("feedback-error")).toBeVisible();
    await page.screenshot({ path: join(SHOTS, `03-failed-${width}.png`) });
  });
}
