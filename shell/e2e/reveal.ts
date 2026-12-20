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
 * 把所有折叠的轮标题点开（唯一可点区域是标题文字按钮）。没有过程行的收尾轮是静态标题，
 * 没有按钮，自然跳过。
 */
export async function expandTurns(page: Page): Promise<void> {
  // 先等回放追平基线：snapshot 骨架上没有轮次结构。
  await expect(page.getByTestId("canvas-baseline")).toHaveCount(0);
  const groups = page.getByTestId("turn-group");
  // 再等画布真的长出内容（消息或轮结构），否则会把「还没回放」当成「没有轮」。
  await expect
    .poll(
      async () =>
        (await groups.count()) + (await page.getByTestId("message-row").count()),
      { timeout: 15_000 },
    )
    .toBeGreaterThan(0);
  if ((await groups.count()) === 0) return;
  await expect(groups.first()).toBeVisible({ timeout: 15_000 });
  // 运行中的轮会随预览行重渲染：按「状态签名」收敛，签名稳定且都已展开才收手，
  // 免得在按钮尚未落位时点空。静态标题没有按钮，签名里记为 `static`。
  const signature = () =>
    groups.evaluateAll((nodes) =>
      nodes.map((node) => {
        const button = node.querySelector<HTMLElement>('[data-testid="turn-title-button"]');
        const expanded = button === null ? "static" : button.getAttribute("aria-expanded");
        return `${node.getAttribute("data-running")}:${expanded}`;
      }),
    );
  let previous = "";
  for (let round = 0; round < 12; round += 1) {
    const states = await signature();
    const current = states.join("|");
    const collapsed = states.filter((value) => value.endsWith(":false")).length;
    if (current === previous && collapsed === 0) return;
    previous = current;
    const pending = page.locator('[data-testid="turn-title-button"][aria-expanded="false"]');
    // 倒序点：每点开一个，它就从待点集合里消失，前面的索引不受影响。
    for (let index = (await pending.count()) - 1; index >= 0; index -= 1) {
      await pending.nth(index).click();
    }
    await page.waitForTimeout(200);
  }
}
