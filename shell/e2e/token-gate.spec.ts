import { expect, test } from "@playwright/test";

const TOKEN_KEY = "minihns.web.token";

test("首访无令牌：先显示 provider 引导，不叠令牌窗且零 /api 请求", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname.startsWith("/api/")) calls.push(url.pathname);
  });

  await page.goto("/");

  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expect(page.getByTestId("token-modal")).toHaveCount(0);
  expect(calls).toEqual([]);

  await page.getByTestId("start-skip").click();
  await expect(page.getByTestId("token-modal")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
});

test("错令牌：401 回到弹窗，令牌不出现在 URL 与正文", async ({ page }) => {
  const wrong = "wrong-token-0123456789";
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, wrong] as const,
  );

  await page.goto("/");

  await expect(page.getByTestId("token-modal")).toBeVisible();
  await expect(page.getByTestId("token-invalid")).toBeVisible();
  expect(page.url()).not.toContain(wrong);
  expect(await page.locator("body").innerText()).not.toContain(wrong);
});

test("protocol 不为 1：显示不兼容横幅且不渲染会话", async ({ page }) => {
  await page.addInitScript(
    ([key]) => localStorage.setItem(key, "e2e-web-token-0123456789abcdef0123"),
    [TOKEN_KEY] as const,
  );
  await page.route("**/api/health", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ protocol: 2, features: ["delta"], capabilities: {} }),
    }),
  );

  await page.goto("/");

  await expect(page.getByTestId("incompatible-banner")).toBeVisible();
  await expect(page.getByTestId("incompatible-banner")).toContainText("2");
  await expect(page.getByTestId("app-ready")).toHaveCount(0);
});
