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
 * 最后一次交互结束后会自动收起总标题，轮标题随之离开 DOM。需要看轮标题的用例
 * 先调它：结束态等自动收起落定再点开，进行中的交互本来就展开，跳过。
 */
export async function expandInteractions(page: Page): Promise<void> {
  // 先等回放追平基线：snapshot 骨架上没有交互/轮次结构。
  await expect(page.getByTestId("canvas-baseline")).toHaveCount(0);
  const groups = page.getByTestId("interaction-group");
  await expect(groups.first()).toBeVisible({ timeout: 15_000 });
  // 结束态的自动折叠有 500ms grace：按「状态签名」收敛，签名稳定且都已展开才收手。
  const signature = () =>
    groups.evaluateAll((nodes) =>
      nodes.map((node) => {
        const title = node.querySelector('[data-testid="interaction-title"]');
        return `${node.getAttribute("data-state")}:${title?.getAttribute("aria-expanded")}`;
      }),
    );
  let previous = "";
  for (let round = 0; round < 12; round += 1) {
    const states = await signature();
    const current = states.join("|");
    const collapsed = states.filter((value) => value.endsWith(":false"));
    if (current === previous && collapsed.length === 0) return;
    previous = current;
    for (let index = 0; index < states.length; index += 1) {
      if (!states[index].endsWith(":false") || states[index].startsWith("running")) continue;
      await groups.nth(index).getByTestId("interaction-title").click();
    }
    await page.waitForTimeout(700);
  }
}
