import type { Page } from "@playwright/test";

/**
 * 「未分组」会累积前面用例留下的历史会话，超过 5 条后旧会话折在「显示更多」后。
 * 只有需要点旧会话的用例调用它；新会话永远在前 5 条内。
 */
export async function revealAll(page: Page): Promise<void> {
  const more = page.locator('[data-testid^="group-show-more-"]');
  for (let attempt = 0; attempt < 20 && (await more.count()) > 0; attempt += 1) {
    await more.first().click();
  }
}
