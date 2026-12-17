import { expect, test, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const STUB = "http://127.0.0.1:19441";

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

function storedValues(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const values: string[] = [];
    for (let index = 0; index < localStorage.length; index += 1) {
      const key = localStorage.key(index);
      if (key !== null) values.push(localStorage.getItem(key) ?? "");
    }
    return values;
  });
}

test("未配置时 token 必填、输入框是 password、提交后不落浏览器", async ({ page, request }) => {
  await page.goto("/");
  await openFeedback(page);

  const token = page.getByTestId("feedback-token");
  await expect(token).toHaveAttribute("type", "password");
  await expect(page.getByTestId("feedback-token-label")).toContainText("必填");

  await page.getByTestId("feedback-body").fill("E2E：反馈正文");
  await expect(page.getByTestId("feedback-submit")).toBeDisabled();

  await token.fill("e2e-feedback-token");
  await expect(page.getByTestId("feedback-submit")).toBeEnabled();
  await page.getByTestId("feedback-submit").click();

  await expect(page.getByTestId("feedback-issue-link")).toHaveAttribute(
    "href",
    "http://127.0.0.1:19441/issues/7",
  );
  // token 只从宿主发往 GitHub；浏览器存储里一份都没有。
  const seen = await request.get(`${STUB}/seen`);
  const payload = (await seen.json()) as { requests: Array<{ authorization: string }> };
  expect(payload.requests.at(-1)?.authorization).toBe("Bearer e2e-feedback-token");
  const values = await storedValues(page);
  expect(values.some((value) => value.includes("e2e-feedback-token"))).toBe(false);
});

test("PAT 无效时显示具体原因、不假装成功、输入框清空", async ({ page }) => {
  await page.goto("/");
  await openFeedback(page);

  await page.getByTestId("feedback-body").fill("E2E：失败分支");
  await page.getByTestId("feedback-token").fill("e2e-bad-token");
  await page.getByTestId("feedback-submit").click();

  await expect(page.getByTestId("feedback-error")).toContainText(
    "反馈 token 无效或缺少 issues: write 权限",
  );
  await expect(page.getByTestId("feedback-issue-link")).toHaveCount(0);
  await expect(page.getByTestId("feedback-token")).toHaveValue("");
});
