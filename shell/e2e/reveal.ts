import { expect, type Page } from "@playwright/test";

/**
 * 「未分组」会累积前面用例留下的历史会话，超过 5 条后旧会话折在「显示更多」后。
 * 只有需要点旧会话的用例调用它；新会话永远在前 5 条内。
 */
export async function revealAll(page: Page): Promise<void> {
  // 等会话列表异步首屏落地，再展开「显示更多」（否则列表未到时 count 为 0 直接返回）。
  await expect(page.locator('[data-testid^="session-item-"]').first()).toBeVisible();
  const more = page.locator('[data-testid^="group-show-more-"]');
  for (let attempt = 0; attempt < 20 && (await more.count()) > 0; attempt += 1) {
    await more.first().click();
  }
}

/**
 * 轮标题默认折叠（运行中的轮只留一行预览），过程行不在 DOM。要看过程行的用例先调它：
 * 把所有折叠的轮标题点开（唯一可点区域是标题文字按钮）。没有工具语义的轮不画折叠行，
 * 调用是空操作。
 */
export async function expandTurns(page: Page): Promise<void> {
  // 先等回放追平基线：snapshot 骨架上没有轮次结构。
  await expect(page.getByTestId("canvas-baseline")).toHaveCount(0);
  const buttons = page.getByTestId("turn-group");
  // 再等画布真的长出内容（消息或轮结构），否则会把「还没回放」当成「没有轮」。
  await expect
    .poll(
      async () =>
        (await buttons.count()) + (await page.getByTestId("message-row").count()),
      { timeout: 15_000 },
    )
    .toBeGreaterThan(0);
  if ((await buttons.count()) === 0) return;
  await expect(buttons.first()).toBeVisible({ timeout: 15_000 });
  // 运行中的轮会随预览行重渲染：按「状态签名」收敛，签名稳定且都已展开才收手，
  // 免得在按钮尚未落位时点空。
  const signature = () =>
    buttons.evaluateAll((nodes) =>
      nodes.map(
        (node) => `${node.getAttribute("data-running")}:${node.getAttribute("data-open")}`,
      ),
    );
  const toggles = page.getByTestId("turn-title-button");
  let previous = "";
  for (let round = 0; round < 12; round += 1) {
    const states = await signature();
    const current = states.join("|");
    const collapsed = states.filter((value) => value.endsWith(":false"));
    if (current === previous && collapsed.length === 0) return;
    previous = current;
    for (let index = 0; index < states.length; index += 1) {
      if (!states[index].endsWith(":false")) continue;
      await toggles.nth(index).click();
    }
    await page.waitForTimeout(200);
  }
}
