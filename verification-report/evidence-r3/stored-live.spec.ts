import { expect, test, type Page } from "@playwright/test";

/** 已定稿但「首块未到」的存盘会话（模拟刚从历史打开）：等回放落定后看 TTFT 组。 */
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const LIVE = "cccc3333cccc3333cccc3333cccc3333";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    ["minihns.web.token", WEB_TOKEN] as const,
  );
});

async function open(page: Page, id: string): Promise<void> {
  await page.goto("/");
  await expect(page.locator('[data-testid^="session-item-"]').first()).toBeVisible();
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const more = page.locator('[data-testid^="group-show-more-"]');
    if ((await more.count()) === 0) break;
    await more.first().click();
  }
  await page.getByTestId(`session-item-${id}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

test("存盘会话的悬空请求：回放落定后 TTFT 组应为「…」", async ({ page }) => {
  await open(page, LIVE);
  let seen = "";
  for (let attempt = 0; attempt < 60; attempt += 1) {
    const snap = await page.evaluate(() => {
      const node = document.querySelector<HTMLElement>('[data-testid="usage-ttft"]');
      return node === null ? "" : `${node.textContent}|${node.getAttribute("data-state")}`;
    });
    if (snap !== "") {
      seen = snap;
      break;
    }
    await page.waitForTimeout(100);
  }
  const bar = await page.getByTestId("usage-bar").innerText();
  console.log("STORED_SNAP " + JSON.stringify({ seen, bar }));
  expect(seen).toBe("…|running");
});
