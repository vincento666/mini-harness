import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { expandTurns, revealAll } from "./reveal";
import { mkdirSync, writeFileSync } from "node:fs";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const HEADERS = { Authorization: `Bearer ${WEB_TOKEN}` };
const S3_SESSION_ID = "0123456789abcdef0123456789abcdef";
const active = new Set<string>();

async function seed(
  api: APIRequestContext,
  name: string,
  fixture: string,
): Promise<{ sessionId: string; workspace: string }> {
  const workspace = `${process.cwd()}/.e2e/${name}`;
  mkdirSync(workspace, { recursive: true });
  writeFileSync(`${workspace}/notes.txt`, "one\ntwo\nthree\n");
  const response = await api.post("/api/sessions", {
    headers: HEADERS,
    data: { provider: "mock", fixture, workspace, approval: "auto" },
  });
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { session_id: string };
  active.add(body.session_id);
  return { sessionId: body.session_id, workspace };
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

async function computed(locator: Locator, props: string[]): Promise<Record<string, string>> {
  return locator.evaluate((element, list) => {
    const style = getComputedStyle(element);
    return Object.fromEntries(list.map((prop) => [prop, style.getPropertyValue(prop)])) as Record<
      string,
      string
    >;
  }, props);
}

async function token(page: Page, name: string): Promise<string> {
  const raw = await page.evaluate(
    (tokenName) => getComputedStyle(document.documentElement).getPropertyValue(tokenName).trim(),
    name,
  );
  const [r, g, b] = raw.split(/\s+/).map(Number);
  return `rgb(${r}, ${g}, ${b})`;
}

/** `turn-block` 的直接子节点：标题行在前，展开后过程区紧随其后。 */
async function blockOrder(block: Locator): Promise<string[]> {
  return block.evaluate((element) =>
    Array.from(element.children).map(
      (child) => child.getAttribute("role") ?? child.getAttribute("data-testid") ?? "",
    ),
  );
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test.afterEach(async ({ request }) => {
  for (const sessionId of [...active]) {
    await request.delete(`/api/sessions/${sessionId}`, { headers: HEADERS }).catch(() => undefined);
    active.delete(sessionId);
  }
});

test("轮标题默认折叠：点开后过程行直接出现，没有 step 层", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v2-groups", "e2e/fixtures/v1-visual.json");
  await runTurn(request, sessionId);
  await open(page, sessionId);

  // 旧的交互总标题已经删掉：画布上只剩用户消息、轮标题与最终正文。
  await expect(page.getByTestId("interaction-group")).toHaveCount(0);
  await expect(page.getByTestId("interaction-title")).toHaveCount(0);
  const turn = page.getByTestId("turn-group");
  await expect(turn).toHaveCount(1);
  await expect(turn).toHaveAttribute("data-running", "false");
  await expect(turn).toHaveAttribute("data-open", "false");
  await expect(turn.getByTestId("turn-title-button")).toHaveAttribute("aria-expanded", "false");
  // 标题是事件语义；行里只有标题文字、图标与箭头，没有用时/速率/次数。
  await expect(page.getByTestId("turn-group-title")).toHaveText("已读取文件");
  await expect(page.getByTestId("turn-group-icon")).toHaveAttribute("data-icon", "file");
  await expect(turn).toHaveText("已读取文件");
  // 唯一 disclosure：包着标题文字与箭头的那个按钮；图标不参与命中。
  await expect(turn.locator("button")).toHaveCount(1);
  await expect(turn.getByTestId("turn-title-button").locator("button")).toHaveCount(0);
  const chev = turn.locator(".turn-chev");
  await expect(chev).toBeVisible();
  // 箭头的旋转靠过渡：出货 token（--duration-fast）必须真的存在，否则整条
  // transition 会按计算值失效成 `all 0s`（独立验收 I-4）。
  const chevDurations = (
    await computed(chev, ["transition-duration", "transition-property"])
  )["transition-duration"].split(", ");
  expect(chevDurations.every((value) => value === "0.1s")).toBe(true);
  expect(
    await turn.getByTestId("turn-title-button").evaluate(
      (element) => element.lastElementChild?.getAttribute("class") ?? "",
    ),
  ).toContain("turn-chev");
  // 箭头紧跟标题（同一行左侧）；标题按钮是行内宽度，不铺满整行也不右对齐。
  // （`.turn` 是纵向 flex，行容器横向被拉伸，所以量箭头而不是行容器右缘。）
  const line = await turn.evaluate((element) => {
    const title = element.querySelector<HTMLElement>('[data-testid="turn-group-title"]');
    const arrow = element.querySelector<HTMLElement>(".turn-chev");
    const canvas = element.closest(".messages");
    const box = (node: Element | null) => node?.getBoundingClientRect();
    const titleBox = box(title);
    const arrowBox = box(arrow);
    const headBox = element.getBoundingClientRect();
    const canvasBox = canvas?.getBoundingClientRect();
    return {
      titleRight: titleBox?.right ?? -1,
      titleCenterY: titleBox === undefined ? -1 : titleBox.top + titleBox.height / 2,
      chevLeft: arrowBox?.left ?? -1,
      chevRight: arrowBox?.right ?? -1,
      chevCenterY: arrowBox === undefined ? -1 : arrowBox.top + arrowBox.height / 2,
      headLeft: headBox.left,
      canvasLeft: canvasBox?.left ?? -1,
      canvasRight: canvasBox?.right ?? -1,
    };
  });
  expect(line.chevLeft).toBeGreaterThanOrEqual(line.titleRight);
  expect(line.chevLeft - line.titleRight).toBeLessThanOrEqual(12);
  expect(Math.abs(line.chevCenterY - line.titleCenterY)).toBeLessThanOrEqual(2);
  expect(line.headLeft - line.canvasLeft).toBeLessThanOrEqual(1);
  expect(line.canvasRight - line.chevRight).toBeGreaterThan(24);

  // 折叠态：过程行与统计都不在 DOM，只剩标题行。
  await expect(page.getByTestId("turn-stats")).toHaveCount(0);
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
  await expect(page.getByTestId("step-group")).toHaveCount(0);
  await expect(page.getByTestId("step-title")).toHaveCount(0);

  // 画布顺序：用户消息 → 轮标题 → 助手正文。
  const order = await page.locator(".messages").evaluate((canvas) => {
    return Array.from(canvas.children)
      .map((child) => child.getAttribute("data-testid") ?? "")
      .filter((id) => id === "message-row" || id === "turn-block");
  });
  expect(order).toEqual(["message-row", "turn-block", "message-row"]);

  const block = page.getByTestId("turn-block").last();
  expect(await blockOrder(block)).toEqual(["turn-group"]);

  const assistant = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
  const messageTop = await assistant.evaluate((element) => (element as HTMLElement).offsetTop);

  await page.getByTestId("turn-title-button").click();

  // 展开后过程区出现在标题行**之后**，过程行直接挂在里面。
  await expect(turn).toHaveAttribute("data-open", "true");
  await expect(turn.getByTestId("turn-title-button")).toHaveAttribute("aria-expanded", "true");
  expect(await blockOrder(block)).toEqual(["turn-group", "region"]);
  // 展开态才露本轮统计；收起态只有图标 + 标题 + 箭头。
  const stats = block.getByTestId("turn-stats");
  // 「1 轮」是常量，不再出现；只报步数、工具调用次数与文件数。
  await expect(stats).not.toContainText("轮");
  await expect(stats).toContainText(/\d+ 步/);
  await expect(stats).toContainText(/\d+ 次工具调用/);
  await expect(stats).toContainText(/\d+ 个文件/);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(1);
  await expect(page.getByTestId("tool-row")).toHaveCount(1);
  const bodyOrder = await block.locator('[role="region"]').evaluate((body) => {
    return Array.from(body.children).map((child) => child.getAttribute("data-testid") ?? "");
  });
  expect(bodyOrder).toEqual(["turn-stats", "reasoning-row", "tool-row"]);

  // 展开父行不代开子行：工具行自己仍是收起的，也没有 region。
  const toolToggle = page.getByTestId("tool-row").locator("button[aria-expanded]");
  await expect(toolToggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByTestId("tool-row").locator('[role="region"]')).toHaveCount(0);

  // 消息随过程行下移：标题在助手正文之前，展开只插入过程行。
  const shift =
    (await assistant.evaluate((element) => (element as HTMLElement).offsetTop)) - messageTop;
  expect(shift).toBeGreaterThan(8);
  // 正文始终不在轮容器里，也不在任何过程 region 里。
  await expect(page.locator('[data-testid="turn-block"] [data-testid="message-row"]')).toHaveCount(0);
  await expect(page.locator('[role="region"] [data-testid="message-row"]')).toHaveCount(0);
  await expect(page.getByTestId("message-row")).toHaveCount(2);

  await page.getByTestId("turn-title-button").click();
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
  await expect(page.getByTestId("message-row")).toHaveCount(2);
});

test("轮标题只有文字响应：图标、箭头与行尾空白都不开合，整行没有 hover 背景", async ({
  page,
  request,
}) => {
  const { sessionId } = await seed(request, "ws-v2-groups-hit", "e2e/fixtures/v1-visual.json");
  await runTurn(request, sessionId);
  await open(page, sessionId);

  const turn = page.getByTestId("turn-group");
  const title = page.getByTestId("turn-group-title");
  const geometry = await turn.evaluate((element) => {
    const box = (node: Element | null) => {
      const rect = node?.getBoundingClientRect();
      return rect === undefined
        ? null
        : {
            left: rect.left,
            right: rect.right,
            top: rect.top,
            bottom: rect.bottom,
            centerX: rect.left + rect.width / 2,
            centerY: rect.top + rect.height / 2,
          };
    };
    return {
      head: box(element),
      icon: box(element.querySelector('[data-testid="turn-group-icon"]')),
      chev: box(element.querySelector(".turn-chev")),
      title: box(element.querySelector('[data-testid="turn-group-title"]')),
    };
  });
  const head = geometry.head;
  const icon = geometry.icon;
  const chevron = geometry.chev;
  const titleBox = geometry.title;
  expect(head).not.toBeNull();
  expect(icon).not.toBeNull();
  expect(chevron).not.toBeNull();
  expect(titleBox).not.toBeNull();
  if (head === null || icon === null || chevron === null || titleBox === null) return;

  const style = async () =>
    computed(turn, ["background-color", "cursor"]);
  const resting = await style();
  // 行容器本身不可点：默认光标不是手型，底色透明。
  expect(resting.cursor).toBe("default");
  expect(resting["background-color"]).toBe("rgba(0, 0, 0, 0)");

  // 行尾空白：悬停与点击都不开合、不出现 hover 背景。
  const blankX = head.right - 12;
  await page.mouse.move(blankX, head.centerY);
  const hoveredBlank = await style();
  expect(hoveredBlank["background-color"]).toBe("rgba(0, 0, 0, 0)");
  await page.mouse.click(blankX, head.centerY);
  await expect(turn).toHaveAttribute("data-open", "false");

  // 图标：不响应。
  await page.mouse.move(icon.centerX, icon.centerY);
  await page.mouse.click(icon.centerX, icon.centerY);
  await expect(turn).toHaveAttribute("data-open", "false");

  // 箭头与标题同属一个按钮：点箭头也开合，且仍没有 hover 背景。
  await page.mouse.move(chevron.centerX, chevron.centerY);
  await page.mouse.click(chevron.centerX, chevron.centerY);
  await expect(turn).toHaveAttribute("data-open", "true");
  await page.mouse.click(chevron.centerX, chevron.centerY);
  await expect(turn).toHaveAttribute("data-open", "false");

  // 标题文字：悬停升色、点击开合；整行仍没有 hover 背景。
  await page.mouse.move(titleBox.centerX, titleBox.centerY);
  expect((await style())["background-color"]).toBe("rgba(0, 0, 0, 0)");
  expect((await computed(title, ["color"]))["color"]).toBe(await token(page, "--fg"));
  await page.mouse.click(titleBox.centerX, titleBox.centerY);
  await expect(turn).toHaveAttribute("data-open", "true");
});

test("运行中标题只说事件语义，过程行才扫光；减少动效后静止且没有行尾统计", async ({
  page,
  request,
}) => {
  const { sessionId } = await seed(request, "ws-v2-groups-live", "e2e/fixtures/s1-cancel-long.json");
  await open(page, sessionId);

  await page.getByTestId("composer-input").fill("跑一个长命令");
  await page.getByTestId("composer-send").click();

  // 运行中：轮标题直接写当前动作，画布上不再有第二条「执行中」。
  const block = page.locator('[data-testid="turn-block"][data-state="running"]').last();
  await expect(block).toBeAttached({ timeout: 15_000 });
  const turn = block.getByTestId("turn-group");
  await expect(turn).toHaveAttribute("data-running", "true");
  await expect(turn).toHaveAttribute("data-open", "false");
  await expect(page.getByTestId("turn-group-title")).toHaveText("正在运行命令", {
    timeout: 15_000,
  });
  // 标题行只有标题：用时、速率、次数与交互总标题的节点都不在。
  await expect(turn).toHaveText("正在运行命令");
  for (const id of [
    "interaction-group",
    "interaction-title",
    "interaction-elapsed",
    "interaction-rate",
    "interaction-metrics",
    "turn-group-meta",
    "turn-elapsed",
    "turn-phase",
  ]) {
    await expect(page.getByTestId(id)).toHaveCount(0);
  }

  // 共享扫光时钟：唯一 animation 在活跃轮根容器 turn-block 上，其余只消费继承的 --sweep-phase。
  const host = block;
  const hostStyle = await computed(host, [
    "animation-name",
    "animation-duration",
    "animation-timing-function",
    "animation-iteration-count",
  ]);
  expect(hostStyle["animation-name"]).toBe("sweep-phase");
  expect(hostStyle["animation-duration"]).toBe("1.6s");
  expect(hostStyle["animation-timing-function"]).toBe("linear");
  expect(hostStyle["animation-iteration-count"]).toBe("infinite");

  // 轮标题消费同一时钟扫光（UAT-B3）：自身不声明 animation。
  const title = page.getByTestId("turn-group-title");
  const phaseStyle = await computed(title, [
    "animation-name",
    "background-clip",
    "-webkit-background-clip",
    "color",
  ]);
  expect(phaseStyle["animation-name"]).toBe("none");
  expect(
    `${phaseStyle["background-clip"]}${phaseStyle["-webkit-background-clip"]}`,
  ).toContain("text");
  expect(phaseStyle["color"]).toBe("rgba(0, 0, 0, 0)");

  // 同一时刻：根容器与后代解析到同一个 --sweep-phase（四处同相）。
  const phases = await block.evaluate((node) => {
    const members = Array.from(
      node.querySelectorAll<HTMLElement>(
        '[data-testid$="-summary"], [data-testid$="-icon"], [data-testid="kapok-sweep"]',
      ),
    );
    const read = (el: Element) => getComputedStyle(el).getPropertyValue("--sweep-phase").trim();
    return {
      root: read(node),
      values: members.map(read),
    };
  });
  expect(phases.root).not.toBe("");
  for (const value of phases.values) expect(value).toBe(phases.root);

  // 分层：相位词只在轮标题；过程行只说具体动作（bash · sleep 20），不重复也不扫光。
  // 运行中的轮默认折叠，先点开标题再校验过程行。
  await page.getByTestId("turn-title-button").last().click();
  const liveStep = page.getByTestId("tool-row").last().getByTestId("tool-row-title");
  await expect(liveStep).toContainText("bash", { timeout: 15_000 });
  await expect(liveStep).not.toContainText("正在");
  await expect(liveStep.locator(".status-shimmer")).toHaveCount(0);

  // 画布内只有一个承载相位的元素：轮标题；底部状态条改报会话进度。
  await expect(page.getByTestId("composer-status")).toHaveCount(0);
  await expect(page.getByTestId("turn-group-title")).toHaveCount(1);

  // prefers-reduced-motion：扫光静止，标题退回静态文字。
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect
    .poll(async () => (await computed(host, ["animation-name"]))["animation-name"])
    .toBe("none");
  await expect
    .poll(async () => (await computed(title, ["background-image"]))["background-image"])
    .toBe("none");
  expect((await computed(title, ["color"]))["color"]).toBe(await token(page, "--fg-secondary"));
  // 行尾本来就没有秒数可留：标题仍是同一句事件语义。
  await expect(title).toHaveText("正在运行命令");

  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.getByTestId("composer-stop").click().catch(() => undefined);
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 20_000 });

  // 停下后轮标题退出运行态：不再动画，回到中性灰，标题换成结束态聚合。
  const ended = page.getByTestId("turn-group").last();
  await expect(ended).toHaveAttribute("data-running", "false", { timeout: 10_000 });
  const endedTitle = ended.getByTestId("turn-group-title");
  await expect(endedTitle).toHaveText("已执行命令");
  expect((await computed(endedTitle, ["animation-name"]))["animation-name"]).toBe("none");
  expect(
    (await computed(ended.locator("xpath=.."), ["animation-name"]))["animation-name"],
  ).toBe("none");
  expect((await computed(endedTitle, ["color"]))["color"]).toBe(await token(page, "--fg-secondary"));
});

test("过程行图标对齐同一条竖轴，展开体无边框卡片", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v2-groups-axis", "e2e/fixtures/v1-visual.json");
  await runTurn(request, sessionId);
  await open(page, sessionId);
  await expandTurns(page);

  const block = page.getByTestId("turn-block").last();
  const region = block.locator('[role="region"]').first();
  await expect(region).toBeVisible();
  expect((await computed(region, ["border-left-width"]))["border-left-width"]).toBe("0px");
  // 过程行直接是轮体的子节点：中间没有 step 容器。
  expect(
    await region.evaluate((body) =>
      Array.from(body.children).map((child) => child.getAttribute("data-testid") ?? ""),
    ),
  ).toEqual(["turn-stats", "reasoning-row", "tool-row"]);

  const icons = block.locator('[data-testid$="-row-icon"]');
  expect(await icons.count()).toBeGreaterThanOrEqual(2);
  const lefts: number[] = [];
  for (let index = 0; index < (await icons.count()); index += 1) {
    lefts.push(
      await icons.nth(index).evaluate((element) => element.getBoundingClientRect().left),
    );
  }
  // 同一缩进轴：图标左缘彼此对齐（±1px）。
  expect(Math.max(...lefts) - Math.min(...lefts)).toBeLessThanOrEqual(1);
  // 标题从图标右侧同一条文字轴起排（16px 图标 + 8px 间距以外的固定缩进）。
  for (const testId of ["reasoning-row", "tool-row"]) {
    const iconLeft = await page
      .getByTestId(`${testId}-icon`)
      .last()
      .evaluate((element) => element.getBoundingClientRect().left);
    const titleLeft = await page
      .getByTestId(`${testId}-title`)
      .last()
      .evaluate((element) => element.getBoundingClientRect().left);
    expect(Math.abs(titleLeft - iconLeft - 24), `${testId} 缩进`).toBeLessThanOrEqual(1);
  }
});

test("滚动时父行随内容移动，不吸顶也不固定", async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 480 });
  // 静态夹具会话只用于展示历史：固定自动恢复失败，避免真实 /resume 注册活句柄占用会话上限。
  await page.route(`**/api/sessions/${S3_SESSION_ID}/resume`, async (route) => {
    await route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        error: { code: "WORKSPACE_MISSING", detail: "恢复的工作区不存在" },
      }),
    });
  });
  await open(page, S3_SESSION_ID);
  // 轮标题默认折叠：先展开，过程行才在画布上。
  await expandTurns(page);

  // 滚动跟随用轮标题行来量。
  const group = page.getByTestId("turn-block").last();
  await expect(group).toBeVisible();
  expect((await computed(group, ["position"]))["position"]).not.toMatch(/sticky|fixed/);

  const scroller = page.getByTestId("canvas-scroll");
  const before = await group.evaluate((element) => element.getBoundingClientRect().top);
  // 等画布内容落定再取样：取样过早时滚动余量还没长出来（v6-layout 同类偶发）。
  await expect
    .poll(async () =>
      scroller.evaluate((element) => element.scrollHeight - element.clientHeight),
    )
    .toBeGreaterThan(32);
  const { initial, max } = await scroller.evaluate((element) => ({
    initial: element.scrollTop,
    max: element.scrollHeight - element.clientHeight,
  }));
  // 滚到更远的一端：两边余量取大者，避免初始位置刚好在中间时位移过小。
  const target = initial >= max / 2 ? 0 : max;
  const applied = await scroller.evaluate((element, top) => {
    element.scrollTop = top;
    return element.scrollTop;
  }, target);
  const scrolled = applied - initial;
  expect(Math.abs(scrolled)).toBeGreaterThan(16);

  // 父行随内容移动：位移与滚动量一致，说明它既没吸顶也没固定。
  await expect
    .poll(async () =>
      Math.abs(
        before -
          (await group.evaluate((element) => element.getBoundingClientRect().top)) -
          scrolled,
      ),
    )
    .toBeLessThanOrEqual(1);
  const moved =
    before - (await group.evaluate((element) => element.getBoundingClientRect().top));
  expect(Math.abs(moved - scrolled)).toBeLessThanOrEqual(1);
});
