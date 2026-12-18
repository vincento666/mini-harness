import { expect, test, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TURNS = "0123456789abcdef0123456789abcdef";
const TIMELINE = "eeee5555eeee5555eeee5555eeee5555";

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

test("键盘聚焦标题按钮的 focus 环，以及声明的过渡是否真的生效", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, TURNS);
  await expect(page.getByTestId("turn-title-button").first()).toBeVisible();

  // 键盘 Tab 到标题按钮（程序化 focus() 不触发 :focus-visible，必须用键盘）
  await page.locator('[data-testid="turn-group-title"]').first().click();
  await page.keyboard.press("Escape");
  let hit = false;
  for (let attempt = 0; attempt < 120; attempt += 1) {
    await page.keyboard.press("Tab");
    const isTitle = await page.evaluate(
      () =>
        (document.activeElement as HTMLElement | null)?.getAttribute("data-testid") ===
        "turn-title-button",
    );
    if (isTitle) {
      hit = true;
      break;
    }
  }
  expect(hit).toBe(true);
  const titleFocus = await page.evaluate(() => {
    const node = document.activeElement as HTMLElement;
    const computed = getComputedStyle(node);
    return {
      focusVisible: node.matches(":focus-visible"),
      "outline-style": computed.outlineStyle,
      "outline-width": computed.outlineWidth,
      "outline-offset": computed.outlineOffset,
      "outline-color": computed.outlineColor,
      "border-radius": computed.borderRadius,
    };
  });
  console.log("TITLE_FOCUS_RING " + JSON.stringify(titleFocus));

  const transitions = await page.evaluate(() => {
    const pick = (selector: string) => {
      const node = document.querySelector<HTMLElement>(selector);
      if (node === null) return null;
      const computed = getComputedStyle(node);
      return {
        property: computed.transitionProperty,
        duration: computed.transitionDuration,
        timing: computed.transitionTimingFunction,
        animation: computed.animationName,
      };
    };
    return { chev: pick(".turn-chev"), head: pick(".turn-head") };
  });
  console.log("TURN_TRANSITIONS " + JSON.stringify(transitions));

  await open(page, TIMELINE);
  await expect(page.getByTestId("timeline-tick").first()).toBeVisible();
  const dash = await page.evaluate(() => {
    const node = document.querySelector<HTMLElement>(".timeline-dash");
    if (node === null) return null;
    const computed = getComputedStyle(node);
    return {
      property: computed.transitionProperty,
      duration: computed.transitionDuration,
      timing: computed.transitionTimingFunction,
    };
  });
  console.log("DASH_TRANSITIONS " + JSON.stringify(dash));

  // 刻度用键盘聚焦时的焦点环细节
  await page.locator('[data-testid="canvas-scroll"]').click({ position: { x: 400, y: 300 } });
  let tickHit = false;
  for (let attempt = 0; attempt < 120; attempt += 1) {
    await page.keyboard.press("Tab");
    const isTick = await page.evaluate(
      () =>
        (document.activeElement as HTMLElement | null)?.getAttribute("data-testid") ===
        "timeline-tick",
    );
    if (isTick) {
      tickHit = true;
      break;
    }
  }
  expect(tickHit).toBe(true);
  const tickFocus = await page.evaluate(() => {
    const node = document.activeElement as HTMLElement;
    const computed = getComputedStyle(node);
    return {
      focusVisible: node.matches(":focus-visible"),
      "outline-style": computed.outlineStyle,
      "outline-width": computed.outlineWidth,
      "outline-offset": computed.outlineOffset,
      "outline-color": computed.outlineColor,
      "border-radius": computed.borderRadius,
      "box-shadow": computed.boxShadow,
      "background-color": computed.backgroundColor,
    };
  });
  console.log("TICK_FOCUS_RING " + JSON.stringify(tickFocus));
});
