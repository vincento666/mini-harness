import { expect, test, type Page } from "@playwright/test";

/**
 * 验收侧独立探针：只用页面可见状态与 computed style 取证，不 import 仓库任何实现代码。
 * 期望值全部由验收侧从事件日志独立复算得到（见 /tmp/verify/probe/recompute.py）。
 */
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";

const ACC = "fedcba9876543210fedcba9876543210"; // 两步 1s / 3s
const MISSING = "aaaa1111aaaa1111aaaa1111aaaa1111"; // 缺首块 1 步 + 有首块 1000ms
const ROLLBACK = "bbbb2222bbbb2222bbbb2222bbbb2222"; // 回拨 1 步 + 有首块 400ms
const LIVE = "cccc3333cccc3333cccc3333cccc3333"; // 唯一步未定稿
const NOCHUNK = "dddd4444dddd4444dddd4444dddd4444"; // 全部定稿但都缺首块
const MIXED = "ffff6666ffff6666ffff6666ffff6666"; // 定稿 2000ms + 一步在跑
const DASHONLY = "9999aaaa9999aaaa9999aaaa9999aaaa"; // 定稿缺首块（有 usage）+ 一步在跑 → 「…」
const TIMELINE = "eeee5555eeee5555eeee5555eeee5555"; // 五条交互
const TURNS = "0123456789abcdef0123456789abcdef"; // 带工具调用的轮

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

async function openSession(page: Page, id: string): Promise<void> {
  await page.goto("/");
  await expect(page.locator('[data-testid^="session-item-"]').first()).toBeVisible();
  const more = page.locator('[data-testid^="group-show-more-"]');
  for (let attempt = 0; attempt < 20 && (await more.count()) > 0; attempt += 1) {
    await more.first().click();
  }
  await page.getByTestId(`session-item-${id}`).click();
  await expect(page.getByTestId("canvas-current")).toBeVisible();
}

async function style(page: Page, selector: string, props: string[]): Promise<Record<string, string>> {
  return page.evaluate(
    ([sel, keys]) => {
      const node = document.querySelector<HTMLElement>(sel as string);
      if (node === null) throw new Error(`缺元素 ${sel as string}`);
      const computed = getComputedStyle(node);
      const out: Record<string, string> = {};
      for (const key of keys as string[]) out[key] = computed.getPropertyValue(key);
      return out;
    },
    [selector, props] as const,
  );
}

// ── 1. TTFT：与验收侧独立复算对齐 ───────────────────────────────────────────────
test("TTFT 均值与事件日志独立复算一致，缺首块/回拨/流式各自按判据", async ({ page }) => {
  const cases: Array<{ id: string; text: string | null; state: string | null }> = [
    // 两步：s1 4s→5s=1000ms，s2 17s→20s=3000ms，均值 2000ms
    { id: ACC, text: "TTFT 均值 2.0 s", state: "settled" },
    // s1 无 chunk 不进样本；s2 20s→21s=1000ms
    { id: MISSING, text: "TTFT 均值 1.0 s", state: "settled" },
    // s1 首块早于请求 5s 不进样本；s2 20.0s→20.4s=400ms
    { id: ROLLBACK, text: "TTFT 均值 400 ms", state: "settled" },
    // 有 usage 的定稿步缺首块 + 一步未定稿：无样本，显示「…」而不是 0
    { id: DASHONLY, text: "…", state: "running" },
    // 全部定稿但都缺首块：没有均值，这一组整体不出现（更不能是 0）
    { id: NOCHUNK, text: null, state: null },
    // 定稿 2000ms + 一步在跑：均值是 2.0 s 且标 running
    { id: MIXED, text: "TTFT 均值 2.0 s", state: "running" },
  ];
  for (const item of cases) {
    await openSession(page, item.id);
    if (item.text === null) {
      await expect(page.getByTestId("usage-ttft")).toHaveCount(0);
      expect(await page.getByTestId("usage-rate").innerText()).not.toContain("0 ms");
      continue;
    }
    const node = page.getByTestId("usage-ttft");
    await expect(node).toHaveText(item.text);
    await expect(node).toHaveAttribute("data-state", item.state as string);
  }

  // 唯一步还没定稿（首块未到、也没有任何 usage）：记录底部实际显示什么
  await openSession(page, LIVE);
  console.log("LIVE_USAGE_BAR " + JSON.stringify(await page.getByTestId("usage-bar").innerText()));
  console.log("LIVE_TTFT_COUNT " + String(await page.getByTestId("usage-ttft").count()));
  console.log("LIVE_EMPTY_COUNT " + String(await page.getByTestId("usage-empty").count()));
});

// ── 2. 轮标题的响应范围 ─────────────────────────────────────────────────────────
test("轮标题只有文字响应点击与 hover，aria-expanded 只在标题按钮上", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await openSession(page, TURNS);
  const group = page.getByTestId("turn-group").first();
  await expect(group).toBeVisible();

  const openState = () => group.getAttribute("data-open");
  const ariaState = () => page.getByTestId("turn-title-button").first().getAttribute("aria-expanded");
  expect(await openState()).toBe("false");
  expect(await ariaState()).toBe("false");

  const boxes = await page.evaluate(() => {
    const head = document.querySelector<HTMLElement>('[data-testid="turn-group"]');
    const icon = document.querySelector<HTMLElement>('[data-testid="turn-group-icon"]');
    const title = document.querySelector<HTMLElement>('[data-testid="turn-group-title"]');
    const chev = head?.querySelector<HTMLElement>(".turn-chev") ?? null;
    const block = head?.closest<HTMLElement>('[data-testid="turn-block"]') ?? null;
    const rect = (node: HTMLElement | null) => {
      const box = node?.getBoundingClientRect();
      return box === undefined || box === null
        ? null
        : { x: box.x, y: box.y, w: box.width, h: box.height, right: box.right };
    };
    return {
      head: rect(head),
      icon: rect(icon),
      title: rect(title),
      chev: rect(chev),
      block: rect(block),
    };
  });
  const center = (box: { x: number; y: number; w: number; h: number }) => ({
    x: box.x + box.w / 2,
    y: box.y + box.h / 2,
  });
  if (boxes.icon === null || boxes.title === null || boxes.chev === null || boxes.block === null) {
    throw new Error("轮标题结构缺元素");
  }

  // 坐标点击：图标 → 不变
  let point = center(boxes.icon);
  await page.mouse.click(point.x, point.y);
  await page.waitForTimeout(150);
  expect(await openState()).toBe("false");
  expect(await ariaState()).toBe("false");

  // 箭头 → 不变
  point = center(boxes.chev);
  await page.mouse.click(point.x, point.y);
  await page.waitForTimeout(150);
  expect(await openState()).toBe("false");

  // 标题与箭头之间的空隙（行内空白）→ 不变
  await page.mouse.click((boxes.title.right + boxes.chev.x) / 2, center(boxes.title).y);
  await page.waitForTimeout(150);
  expect(await openState()).toBe("false");

  // 整行行尾空白（标题行右侧、块内）→ 不变
  await page.mouse.click(boxes.block.right - 12, center(boxes.title).y);
  await page.waitForTimeout(150);
  expect(await openState()).toBe("false");

  // 标题文字 → 开合（唯一可点区域）
  point = center(boxes.title);
  await page.mouse.click(point.x, point.y);
  await expect(group).toHaveAttribute("data-open", "true");
  expect(await ariaState()).toBe("true");
  await page.mouse.click(point.x, point.y);
  await expect(group).toHaveAttribute("data-open", "false");
  expect(await ariaState()).toBe("false");

  // aria-expanded 只挂在标题按钮上：块内其它元素没有这个属性
  const expandedOwners = await page.evaluate(() =>
    [...document.querySelectorAll("[aria-expanded]")].filter((node) =>
      node.closest('[data-testid="turn-block"]') !== null,
    ).length,
  );
  expect(expandedOwners).toBe(1);
  const groupAttrs = await group.evaluate((node) => node.getAttribute("aria-expanded"));
  expect(groupAttrs).toBeNull();

  // hover：整行任何位置都没有背景色；只有标题文字变色
  const bg = async () =>
    (await style(page, '[data-testid="turn-group"]', ["background-color"]))["background-color"];
  const titleColor = async () =>
    (await style(page, '[data-testid="turn-group-title"]', ["color"]))["color"];
  // 常态色：先把指针挪开（上一次点击把鼠标留在了标题上）
  await page.mouse.move(700, 500);
  await page.waitForTimeout(150);
  const restingTitle = await titleColor();

  const hoverPoints = [
    center(boxes.icon),
    center(boxes.chev),
    { x: boxes.block.right - 12, y: center(boxes.title).y },
    { x: (boxes.title.right + boxes.chev.x) / 2, y: center(boxes.title).y },
  ];
  for (const probe of hoverPoints) {
    await page.mouse.move(probe.x, probe.y);
    await page.waitForTimeout(120);
    expect(await bg()).toBe("rgba(0, 0, 0, 0)");
    expect(await titleColor()).toBe(restingTitle);
  }
  await page.mouse.move(center(boxes.title).x, center(boxes.title).y);
  await page.waitForTimeout(120);
  expect(await bg()).toBe("rgba(0, 0, 0, 0)");
  expect(await titleColor()).not.toBe(restingTitle);
});

// ── 3. 时间轴 ─────────────────────────────────────────────────────────────────
test("时间轴三档刻度、气泡只在 hover、点击定位、Tab 只有焦点环", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 600 });
  await openSession(page, TIMELINE);
  const rail = page.getByTestId("session-timeline");
  await expect(rail).toBeVisible();
  const ticks = page.getByTestId("timeline-tick");
  await expect(ticks).toHaveCount(5);

  const dashWidth = (index: number) =>
    ticks
      .nth(index)
      .locator(".timeline-dash")
      .evaluate((node) => node.getBoundingClientRect().width);

  // 常态
  expect(await dashWidth(1)).toBe(5);

  // hover 档
  await ticks.nth(1).hover();
  await expect.poll(async () => dashWidth(1)).toBe(9);

  // 气泡：只有 hover 才出
  const preview = page.getByTestId("timeline-preview");
  await expect(preview).toBeVisible();
  const timeText = await page.getByTestId("timeline-time").innerText();
  console.log("TIMELINE_TIME_TEXT " + JSON.stringify(timeText));
  expect(timeText).toMatch(/\d/);

  // 内容：时间在顶部、用户摘要正常字重、回答摘要弱化；都左对齐
  const layout = await page.evaluate(() => {
    const box = (testId: string) => {
      const node = document.querySelector<HTMLElement>(`[data-testid="${testId}"]`);
      if (node === null) return null;
      const rect = node.getBoundingClientRect();
      const computed = getComputedStyle(node);
      return {
        top: rect.top,
        left: rect.left,
        size: computed.fontSize,
        weight: computed.fontWeight,
        color: computed.color,
        align: computed.textAlign,
      };
    };
    return { time: box("timeline-time"), user: box("timeline-user"), answer: box("timeline-answer") };
  });
  if (layout.time === null || layout.user === null || layout.answer === null) {
    throw new Error("气泡缺元素");
  }
  expect(layout.time.top).toBeLessThan(layout.user.top);
  expect(layout.user.top).toBeLessThan(layout.answer.top);
  expect(Math.abs(layout.time.left - layout.user.left)).toBeLessThan(1);
  expect(Math.abs(layout.user.left - layout.answer.left)).toBeLessThan(1);
  expect(Number(layout.user.weight)).toBeLessThanOrEqual(400);
  expect(parseFloat(layout.answer.size)).toBeLessThan(parseFloat(layout.user.size));
  expect(layout.answer.color).not.toBe(layout.user.color);
  expect(layout.user.align).toBe("left");
  expect(layout.answer.align).toBe("left");

  // 点击：选中档 13px、滚到该消息、离开 hover 后气泡消失
  const beforeScroll = await page.evaluate(
    () => document.querySelector<HTMLElement>('[data-testid="canvas-scroll"]')?.scrollTop ?? 0,
  );
  await ticks.nth(3).click();
  await expect(ticks.nth(3)).toHaveAttribute("data-selected", "true");
  await expect(ticks.nth(3)).toHaveAttribute("aria-current", "true");
  await page.mouse.move(700, 120);
  await expect(preview).toHaveCount(0);
  await expect.poll(async () => dashWidth(3)).toBe(13);
  // 选中不影响未选中的刻度
  await expect.poll(async () => dashWidth(0)).toBe(5);

  const scrollState = await page.evaluate(() => {
    const scroller = document.querySelector<HTMLElement>('[data-testid="canvas-scroll"]');
    const seq = document
      .querySelector<HTMLElement>('[data-testid="timeline-tick"][data-selected="true"]')
      ?.getAttribute("data-seq");
    const row = document.querySelector<HTMLElement>(`[data-testid="message-row"][data-seq="${seq}"]`);
    if (scroller === null || row === null) return null;
    return {
      scrollTop: scroller.scrollTop,
      offset: row.getBoundingClientRect().top - scroller.getBoundingClientRect().top,
    };
  });
  if (scrollState === null) throw new Error("定位失败");
  console.log("SCROLL_STATE " + JSON.stringify({ beforeScroll, ...scrollState }));
  expect(Math.abs(scrollState.scrollTop - beforeScroll)).toBeGreaterThan(50);
  expect(Math.abs(scrollState.offset - 12)).toBeLessThan(4);

  // 选中态不出气泡：再次移开并确认
  await expect(preview).toHaveCount(0);

  // Tab 聚焦：落到刻度上时只有焦点环，不出气泡
  await page.locator('[data-testid="canvas-scroll"]').click({ position: { x: 400, y: 300 } });
  let focused = false;
  for (let attempt = 0; attempt < 80; attempt += 1) {
    await page.keyboard.press("Tab");
    const isTick = await page.evaluate(
      () =>
        (document.activeElement as HTMLElement | null)?.getAttribute("data-testid") ===
        "timeline-tick",
    );
    if (isTick) {
      focused = true;
      break;
    }
  }
  expect(focused).toBe(true);
  const focusRing = await page.evaluate(() => {
    const node = document.activeElement as HTMLElement;
    const computed = getComputedStyle(node);
    return {
      focusVisible: node.matches(":focus-visible"),
      outlineStyle: computed.outlineStyle,
      outlineWidth: computed.outlineWidth,
      outlineColor: computed.outlineColor,
      background: computed.backgroundColor,
    };
  });
  expect(focusRing.focusVisible).toBe(true);
  expect(focusRing.outlineStyle).toBe("solid");
  expect(parseFloat(focusRing.outlineWidth)).toBeGreaterThan(0);
  expect(focusRing.background).toBe("rgba(0, 0, 0, 0)");
  await expect(preview).toHaveCount(0);
});

// ── 4. computed style 审计（token / 圆角 / 间距 / hover / focus） ────────────────
test("新控件的 computed style 逐项落表", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 600 });
  await openSession(page, TIMELINE);
  const ticks = page.getByTestId("timeline-tick");
  await expect(ticks.first()).toBeVisible();

  const dump: Record<string, Record<string, string>> = {};
  const dashProps = ["width", "height", "border-radius", "background-color", "transition-property"];
  dump["dash.resting"] = await style(page, ".timeline-dash", dashProps);
  await ticks.nth(1).hover();
  await expect(page.getByTestId("timeline-preview")).toBeVisible();
  await expect
    .poll(async () => style(page, ".timeline-preview", ["visibility"]).then((s) => s["visibility"]))
    .toBe("visible");
  dump["dash.hover"] = await ticks.nth(1).locator(".timeline-dash").evaluate((node) => {
    const computed = getComputedStyle(node);
    return {
      width: computed.width,
      height: computed.height,
      "border-radius": computed.borderRadius,
      "background-color": computed.backgroundColor,
      "transition-property": computed.transitionProperty,
    };
  });
  dump["preview"] = await style(page, ".timeline-preview", [
    "background-color",
    "border-radius",
    "padding-top",
    "padding-left",
    "box-shadow",
  ]);
  dump["time"] = await style(page, ".timeline-time", ["font-size", "line-height", "color", "text-align"]);
  dump["user"] = await style(page, ".timeline-user", ["font-size", "line-height", "font-weight", "color", "text-align", "margin-top"]);
  dump["answer"] = await style(page, ".timeline-answer", ["font-size", "line-height", "color", "text-align", "margin-top"]);
  dump["tick"] = await style(page, ".timeline-tick", ["width", "height", "border-radius", "padding"]);
  dump["rail"] = await style(page, ".timeline-rail", ["width", "height", "position", "z-index"]);

  await ticks.nth(2).click();
  await page.mouse.move(700, 120);
  dump["dash.selected"] = await ticks.nth(2).locator(".timeline-dash").evaluate((node) => {
    const computed = getComputedStyle(node);
    return { width: computed.width, "background-color": computed.backgroundColor };
  });

  await page.goto("/");
  await expect(page.locator('[data-testid^="session-item-"]').first()).toBeVisible();
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const more = page.locator('[data-testid^="group-show-more-"]');
    if ((await more.count()) === 0) break;
    await more.first().click();
  }
  await page.getByTestId(`session-item-${TURNS}`).click();
  await expect(page.getByTestId("turn-group").first()).toBeVisible();
  dump["turnHead"] = await style(page, ".turn-head", [
    "background-color",
    "padding-top",
    "padding-left",
    "gap",
    "min-height",
  ]);
  dump["turnTitle"] = await style(page, ".turn-title", [
    "font-size",
    "line-height",
    "font-weight",
    "color",
  ]);
  dump["turnChev"] = await style(page, ".turn-chev", ["width", "height", "color", "opacity"]);
  dump["turnMark"] = await style(page, ".turn-mark", ["width", "height", "color"]);
  await page.getByTestId("turn-title-button").first().focus();
  dump["turnTitleButton.focus"] = await style(page, ".turn-title-button", [
    "outline-style",
    "outline-width",
    "outline-color",
    "border-radius",
  ]);

  await page.getByTestId("turn-title-button").first().click();
  await expect(page.getByTestId("turn-stats")).toBeVisible();
  console.log(
    "TURN_STATS_TEXT " +
      JSON.stringify(await page.getByTestId("turn-stats").innerText()),
  );
  dump["turnStats"] = await style(page, ".turn-stats", [
    "padding-left",
    "font-size",
    "line-height",
    "color",
    "gap",
  ]);
  dump["usageGroup"] = await style(page, ".usage-group", ["gap", "font-size", "color"]);
  dump["usageTtft"] = await style(page, '[data-testid="usage-ttft"]', ["font-size", "color"]);

  console.log("COMPUTED_STYLE_DUMP " + JSON.stringify(dump, null, 2));
});
