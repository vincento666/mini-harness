import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const WRITE_FIXTURE = "e2e/fixtures/permission-write.json";

const SETTINGS = {
  profiles: [],
  defaults: { preset: "standard" },
  display: { theme: "system", showCodes: false },
  notifications: { enabled: true },
};

const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  approval: "ask" | "auto",
): Promise<string> {
  const response = await api.post("/api/sessions", {
    headers: { Authorization: `Bearer ${WEB_TOKEN}` },
    data: {
      provider: "mock",
      fixture: WRITE_FIXTURE,
      approval,
      sandbox: "workspace-write",
      workspace: `${process.cwd()}/.e2e-p15/${name}`,
    },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
}

async function open(
  page: Page,
  api: APIRequestContext,
  name: string,
  approval: "ask" | "auto",
): Promise<string> {
  const sessionId = await seed(api, name, approval);
  await page.goto("/");
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("composer-input")).toBeEnabled();
  return sessionId;
}

async function send(page: Page, text: string): Promise<void> {
  const input = page.getByTestId("composer-input");
  await input.fill(text);
  await input.press("Enter");
}

async function pick(page: Page, label: string): Promise<void> {
  await page.getByTestId("permission-select").click();
  await page.getByTestId("permission-option").filter({ hasText: label }).click();
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, JSON.stringify(settings));
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, SETTINGS] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request
      .delete(`/api/sessions/${sessionId}`, {
        headers: { Authorization: `Bearer ${WEB_TOKEN}` },
      })
      .catch(() => undefined);
    active.delete(sessionId);
  }
});

test("切到只读后 write 被围栏拒绝，切回工作区可写后恢复", async ({ page, request }) => {
  await open(page, request, "ws-permission-readonly", "auto");

  await send(page, "先写一次");
  await expect(page.getByTestId("message-row").filter({ hasText: "写完了" })).toHaveCount(1);

  await pick(page, "只读");
  await expect(page.getByTestId("permission-pending")).toBeVisible();
  await send(page, "第二句");
  await expect(page.getByTestId("permission-label")).toHaveText("只读");
  await expect(page.getByTestId("session-header-sandbox")).toHaveText("只读");
  // 围栏卡住在收起的轮里：展开本轮过程才看得到。
  await page.getByRole("button", { name: "展开本轮过程" }).last().click();
  await expect(page.getByTestId("fence-card")).toBeVisible();
  await expect(page.getByTestId("permission-pending")).toHaveCount(0);

  await pick(page, "工作区可写");
  await send(page, "第三句");
  await expect(page.getByTestId("message-row").filter({ hasText: "写完了" })).toHaveCount(2);
});

test("完全访问要先确认风险，之后写不再问审批", async ({ page, request }) => {
  await open(page, request, "ws-permission-full", "ask");

  await pick(page, "完全访问");
  const dialog = page.getByTestId("permission-confirm");
  await expect(dialog).toBeVisible();
  await expect(page.getByTestId("permission-confirm-ok")).toBeDisabled();
  await page.getByTestId("permission-confirm-check").check();
  await page.getByTestId("permission-confirm-ok").click();

  await expect(page.getByTestId("permission-pending")).toBeVisible();
  await send(page, "写一次");
  await expect(page.getByTestId("approval-bar")).toHaveCount(0);
  await expect(page.getByTestId("session-header-danger")).toBeVisible();
  await expect(page.getByTestId("message-row").filter({ hasText: "写完了" })).toHaveCount(1);

  await pick(page, "工作区可写");
  await send(page, "再写一次");
  await expect(page.getByTestId("session-header-danger")).toHaveCount(0);
  await expect(page.getByTestId("approval-bar")).toBeVisible();
});

test("侧栏与浮窗几何：四图标、28px 行、设置不撑开侧栏", async ({ page, request }) => {
  const sessionId = await open(page, request, "ws-permission-geometry", "auto");

  const header = page.getByTestId("sidebar-header");
  await expect(header.getByRole("button")).toHaveCount(4);

  const groupRow = page.getByTestId("workspace-select-ungrouped").locator("..");
  const groupBox = await groupRow.boundingBox();
  expect(Math.abs((groupBox?.height ?? 0) - 28)).toBeLessThanOrEqual(1);

  await page.getByTestId(`session-item-${sessionId}`).hover();
  const menuTrigger = page.getByTestId(`session-menu-${sessionId}`);
  const menuBox = await menuTrigger.boundingBox();
  expect(menuBox?.width ?? 0).toBeGreaterThanOrEqual(24);
  expect(menuBox?.height ?? 0).toBeGreaterThanOrEqual(24);

  const sidebar = page.getByTestId("session-sidebar");
  const before = await sidebar.evaluate((node) => node.scrollHeight);
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  const after = await sidebar.evaluate((node) => node.scrollHeight);
  expect(after).toBe(before);

  const dialog = await page.getByTestId("settings-dialog").boundingBox();
  const viewport = page.viewportSize();
  if (dialog !== null && viewport !== null) {
    const left = dialog.x;
    const right = viewport.width - (dialog.x + dialog.width);
    expect(Math.abs(left - right)).toBeLessThanOrEqual(2);
  }
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("settings-dialog")).toHaveCount(0);
});
