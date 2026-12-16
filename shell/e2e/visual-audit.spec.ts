import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { revealAll } from "./reveal";

/**
 * 视觉审计截图（不进默认门禁，`playwright.config.ts` 的 testIgnore 排除）。
 *
 * 用途：UI token 收口这类「视觉输出必须等价」的改动，用同一视口、同一 fixture、
 * 同一 reduced-motion 条件下拍一组定版截图，改动前后逐像素比对。
 * 运行：`npx playwright test -c playwright.config.ts e2e/visual-audit.spec.ts`
 *   基线侧：把本文件与 config 一同复制到基线 worktree 后跑同一条命令。
 * 产物：`docs/verification/shell-ui-visual-alignment-evidence/`。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const OUT = "../docs/verification/shell-ui-visual-alignment-evidence";
const VIEWPORT = { width: 1440, height: 900 };

const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  fixture: string,
): Promise<string> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return body.session_id;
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

async function open(page: Page, sessionId: string): Promise<void> {
  await page.goto("/");
  await revealAll(page);
  await page.getByTestId(`session-item-${sessionId}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize(VIEWPORT);
  await page.addInitScript(
    ([tokenKey, token, settingsKey, settings]) => {
      localStorage.setItem(tokenKey, token);
      localStorage.setItem(settingsKey, settings);
    },
    [TOKEN_KEY, WEB_TOKEN, SETTINGS_KEY, JSON.stringify({
      profiles: [],
      defaults: { preset: "standard" },
      display: { theme: "dark", showCodes: false },
      notifications: { enabled: true },
    })] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("收口前后逐像素比对用的定版截图", async ({ page, request }) => {
  mkdirSync(OUT, { recursive: true });

  const markdown = await seed(request, "ws-visual-markdown", "e2e/fixtures/v6-markdown.json");
  await runTurn(request, markdown);
  const tools = await seed(request, "ws-visual-tools", "e2e/fixtures/v1-visual.json");
  await runTurn(request, tools);

  // 1. 正文排版与消息层级（暗色）
  await open(page, markdown);
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/01-canvas-dark.png` });

  // 2. 侧栏会话行（静置 + hover 出菜单）
  await page.getByTestId(`session-item-${tools}`).hover();
  await page.screenshot({ path: `${OUT}/02-sidebar-hover.png` });

  // 3. composer 卡与卡下统计行
  const card = page.getByTestId("composer-card");
  await expect(card).toBeVisible();
  await card.screenshot({ path: `${OUT}/03-composer.png` });

  // 4. 过程行展开（24px 摘要行、无引导线）
  await open(page, tools);
  await page.getByTestId("turn-group").last().locator("button[aria-expanded]").click();
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${OUT}/04-process-row.png` });

  // 5. 用量账单面板（z-panel 层与 shadow-panel）
  await page.getByTestId("usage-toggle").click();
  await expect(page.getByTestId("usage-bill")).toBeVisible();
  await page.screenshot({ path: `${OUT}/05-usage-bill.png` });
  await page.keyboard.press("Escape");

  // 6. 设置浮窗（z-dialog 层与 shadow-modal）
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await page.getByTestId("settings-tab-defaults").click();
  await page.screenshot({ path: `${OUT}/06-settings.png` });

  // 7. 同一画布切浅色：两套主题的语义 token 必须都等价
  await page.getByTestId("display-theme").selectOption("light");
  await page.keyboard.press("Escape");
  await page.mouse.move(0, 0);
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.screenshot({ path: `${OUT}/07-canvas-light.png` });
});
