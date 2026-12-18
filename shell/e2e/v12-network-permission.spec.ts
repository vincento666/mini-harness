import { expect, test } from "@playwright/test";
import { mkdirSync } from "node:fs";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const OUT = "../docs/verification/interaction-summary-collapse";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
  await page.setViewportSize({ width: 1440, height: 900 });
});

/**
 * 设置的「审批与沙箱」页签里，联网权限是长条胶囊开关（不是 checkbox）：
 * 默认开启，关闭时写清「工具将无法联网」，选择进 `shell:settings:1`。
 */
test("设置·审批与沙箱：联网权限是胶囊开关，关闭提示工具将无法联网（1440/720）", async ({ page }) => {
  mkdirSync(OUT, { recursive: true });
  await page.goto("/");
  await expect(page.getByTestId("app-ready")).toBeVisible();
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await page.getByTestId("settings-tab-approval").click();

  const toggle = page.getByTestId("defaults-network-access");
  await expect(toggle).toBeVisible();
  await expect(toggle).toHaveAttribute("role", "switch");
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await expect(page.getByTestId("network-access-hint")).toHaveText("工具可访问网络");

  const geometry = await toggle.evaluate((element) => {
    const style = getComputedStyle(element);
    const box = element.getBoundingClientRect();
    const section = element.closest('[data-testid="settings-network"]');
    return {
      tag: element.tagName.toLowerCase(),
      width: Math.round(box.width),
      height: Math.round(box.height),
      radius: style.borderRadius,
      checkboxes: section === null ? -1 : section.querySelectorAll('input[type="checkbox"]').length,
    };
  });
  // 滑块随开关滑动：开 = 右移 16px，关 = 回到 0。
  const knobOffset = async (): Promise<number> =>
    toggle.evaluate((element) => {
      const knob = element.querySelector(".capsule-knob");
      if (!(knob instanceof HTMLElement)) return -1;
      const match = /matrix\(1, 0, 0, 1, ([\d.]+),/.exec(getComputedStyle(knob).transform);
      return Math.round(Number(match?.[1] ?? 0));
    });
  // 胶囊而不是 checkbox：button + role=switch、36×20、圆角 999px、区块里没有 checkbox。
  expect(geometry.tag).toBe("button");
  expect(geometry.width).toBe(36);
  expect(geometry.height).toBe(20);
  expect(geometry.radius).toBe("999px");
  expect(geometry.checkboxes).toBe(0);
  await expect.poll(knobOffset).toBe(16);

  await page.screenshot({ path: `${OUT}/network-permission-on-1440.png` });
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await expect(page.getByTestId("network-access-hint")).toHaveText("工具将无法联网");
  await expect.poll(knobOffset).toBe(0);
  await expect
    .poll(() => page.evaluate((key) => localStorage.getItem(key) ?? "", SETTINGS_KEY))
    .toContain('"network_access":false');
  await page.screenshot({ path: `${OUT}/network-permission-off-1440.png` });

  await page.setViewportSize({ width: 720, height: 900 });
  // 设置浮窗已挂到 body，缩到 720 仍留在视口里，不需要再叫回左栏。
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await expect(toggle).toBeVisible();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await page.screenshot({ path: `${OUT}/network-permission-off-720.png` });
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await page.screenshot({ path: `${OUT}/network-permission-on-720.png` });
});
