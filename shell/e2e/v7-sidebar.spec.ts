import { expect, test } from "@playwright/test";
import { revealAll } from "./reveal";

/**
 * UAT-A7：左栏「切换视图」菜单与「新建分组」的原生目录选择器。
 *
 * 原生对话框在 Electron 主进程里，这里用注入的 `minihnsDesktop` 桥代替浏览器侧；
 * 判据是「选中后回填路径」，不是对话框本身（对话框由 desktop 侧 `dialog:pick-directory` 提供）。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
  await page.setViewportSize({ width: 1440, height: 900 });
});

test("切换视图弹菜单可按分组/平铺排列，新建分组用原生目录选择器", async ({ page }) => {
  await page.addInitScript(() => {
    (window as unknown as { minihnsDesktop?: unknown }).minihnsDesktop = {
      pickDirectory: () => Promise.resolve("/tmp/picked-ws"),
    };
  });
  await page.goto("/");
  await revealAll(page);

  await page.getByTestId("group-view-toggle").click();
  await expect(page.getByTestId("view-menu")).toBeVisible();
  await expect(page.getByTestId("view-mode-grouped")).toHaveAttribute("aria-checked", "true");

  await page.getByTestId("view-mode-flat").click();
  await expect(page.getByTestId("view-menu")).toHaveCount(0);
  await expect(page.locator(".session-groups")).toHaveClass(/is-flat/);

  await page.getByTestId("group-view-toggle").click();
  await expect(page.getByTestId("view-mode-flat")).toHaveAttribute("aria-checked", "true");
  await page.getByTestId("view-mode-grouped").click();
  await expect(page.locator(".session-groups")).not.toHaveClass(/is-flat/);

  await page.getByTestId("new-workspace-open").click();
  await expect(page.getByTestId("new-workspace-dialog")).toBeVisible();
  await page.getByTestId("new-workspace-pick").click();
  await expect(page.getByTestId("new-workspace-path")).toHaveValue("/tmp/picked-ws");
});
