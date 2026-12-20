import { expect, test } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const auth = { Authorization: `Bearer ${WEB_TOKEN}` };

let providerId: string | null = null;
test.beforeEach(async ({ page, request }) => {
  const seeded = await request.post("/api/providers", {
    headers: auth,
    data: { mode: "preset", preset: "deepseek", token: "e2e-dummy-token" },
  });
  expect(seeded.status()).toBe(201);
  providerId = ((await seeded.json()) as { provider: { id: string } }).provider.id;
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  if (providerId !== null) {
    await request.delete(`/api/providers/${providerId}`, { headers: auth }).catch(() => undefined);
    providerId = null;
  }
});

test("门户选模型与权限：芯片即时更新、菜单有勾选、新建会话带上选择", async ({ page }) => {
  const consoleErrors: string[] = [];
  const selectionRequests: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("request", (sent) => {
    if (sent.method() !== "POST") return;
    const path = new URL(sent.url()).pathname;
    if (path.endsWith("/model") || path.endsWith("/permission")) selectionRequests.push(path);
  });

  await page.goto("/");
  await expect(page.getByTestId("canvas-empty")).toBeVisible();

  // 模型：点选后菜单收起、芯片立刻换字，重开菜单看得到勾选。
  await expect(page.getByTestId("model-label")).toHaveText("选择模型");
  await page.getByTestId("model-select").click();
  await expect(page.getByTestId("model-option")).toContainText("deepseek/deepseek-chat");
  await page.getByTestId("model-option").click();
  await expect(page.getByTestId("model-menu")).toHaveCount(0);
  await expect(page.getByTestId("model-label")).toHaveText("deepseek/deepseek-chat");

  await page.getByTestId("model-select").click();
  const modelOption = page.getByTestId("model-option");
  await expect(modelOption).toHaveAttribute("data-active", "true");
  await expect(modelOption).toHaveClass(/selected/);
  expect(
    await modelOption
      .locator(".check")
      .evaluate((node) => getComputedStyle(node).opacity),
  ).toBe("1");

  // 权限：同样要有选中态与文案。
  await page.getByTestId("permission-select").click();
  await page.locator('[data-testid="permission-option"][data-mode="readonly"]').click();
  await expect(page.getByTestId("permission-menu")).toHaveCount(0);
  await expect(page.getByTestId("permission-label")).toHaveText("只读");

  await page.getByTestId("permission-select").click();
  const permissionOption = page.locator(
    '[data-testid="permission-option"][data-mode="readonly"]',
  );
  await expect(permissionOption).toHaveAttribute("data-active", "true");
  await expect(permissionOption).toHaveClass(/selected/);

  // 门户选择只存在本地；不发会话内 /model 或 /permission 请求，也不报控制台错误。
  expect(selectionRequests).toEqual([]);
  expect(consoleErrors).toEqual([]);

  // 新建会话：把选择真正交给宿主。这里只截住边界请求验 payload；
  // 宿主对该测试实例带 `--fixture`，非 mock provider 会被装配层拒绝，见验证报告里的真实 host 复核。
  await page.route("**/api/sessions", (route) => {
    if (route.request().method() !== "POST") return route.continue();
    return route.fulfill({
      status: 400,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "INVALID_ARGUMENT", detail: "e2e 截住建会话请求" },
      }),
    });
  });
  const pendingCreate = page.waitForRequest(
    (sent) =>
      sent.method() === "POST" && new URL(sent.url()).pathname === "/api/sessions",
  );
  const input = page.getByTestId("composer-input");
  await input.fill("选好模型和权限再建会话");
  await input.press("Enter");

  const body = (await pendingCreate).postDataJSON() as Record<string, unknown>;
  expect(body).toMatchObject({
    provider_id: providerId,
    sandbox: "read-only",
    approval: "ask",
  });
  expect(body).not.toHaveProperty("provider");
  expect(body).not.toHaveProperty("model");
  expect(body).not.toHaveProperty("base_url");
  expect(body).not.toHaveProperty("fixture");
});
