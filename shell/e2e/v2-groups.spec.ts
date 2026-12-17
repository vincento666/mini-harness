import { expect, test, type APIRequestContext, type Locator, type Page } from "@playwright/test";
import { expandSteps, revealAll } from "./reveal";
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

/** `turn-block` 的直接子节点：展开时子行容器在前，父行在后。 */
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

test("轮首父行默认折叠：点开后子行容器在标题行之后，子行自身仍收起", async ({
  page,
  request,
}) => {
  const { sessionId } = await seed(request, "ws-v2-groups", "e2e/fixtures/v1-visual.json");
  await runTurn(request, sessionId);
  await open(page, sessionId);

  // 结束后整次交互收进总标题：外面只剩用户消息与最终总结正文。
  const interaction = page.getByTestId("interaction-group").last();
  await expect(interaction).toHaveAttribute("data-state", "done");
  await expect(interaction.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  await expect(page.getByTestId("turn-group")).toHaveCount(0);
  await expect(page.getByTestId("message-row")).toHaveCount(2);
  const order = await page.locator(".messages").evaluate((canvas) => {
    return Array.from(canvas.children)
      .map((child) => child.getAttribute("data-testid") ?? "")
      .filter((id) => id === "message-row" || id === "interaction-group");
  });
  expect(order).toEqual(["message-row", "interaction-group", "message-row"]);

  // 展开总标题才看得到轮标题；轮标题自己仍是收起的。
  await interaction.getByTestId("interaction-title").click();
  const block = page.getByTestId("turn-block").last();
  const group = block.getByTestId("turn-group");
  await expect(group).toHaveAttribute("data-running", "false");
  await expect(group).toHaveAttribute("data-open", "false");
  await expect(group.locator("button[aria-expanded]")).toHaveAttribute("aria-expanded", "false");
  // 每个父行都有唯一 disclosure，chevron 在其中。
  await expect(group.locator("button[aria-expanded]")).toHaveCount(1);
  await expect(group.locator("svg").last()).toBeVisible();

  // 父行是轮首：折叠时子行不在 DOM。
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
  const bodyOrder = await interaction.locator('[role="region"]').evaluate((body) => {
    return Array.from(body.children).map((child) => child.getAttribute("data-testid") ?? "");
  });
  expect(bodyOrder).toEqual(["turn-block"]);
  expect(await blockOrder(block)).toEqual(["turn-group"]);

  const assistant = page.locator('[data-testid="message-row"][data-role="assistant"]').last();
  const messageTop = await assistant.evaluate((element) => (element as HTMLElement).offsetTop);

  await group.locator("button[aria-expanded]").click();

  // 展开后子行容器出现在标题行**之后**（轮首标题，助手正文在步骤体后）。
  await expect(group).toHaveAttribute("data-open", "true");
  expect(await blockOrder(block)).toEqual(["turn-group", "region"]);
  // 轮展开后先看到 step 标题：步骤默认折叠，动作行不在 DOM。
  await expect(page.getByTestId("step-title")).toHaveCount(2);
  await expect(page.getByTestId("step-title").first()).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(0);
  await expandSteps(page);
  await expect(page.getByTestId("step-group").first()).toHaveAttribute("data-open", "true");
  await expect(page.getByTestId("tool-row")).toHaveCount(1);
  await expect(page.getByTestId("reasoning-row")).toHaveCount(1);

  // 展开父行不代开子行：工具行自己仍是收起的，也没有 region。
  const toolToggle = page.getByTestId("tool-row").locator("button[aria-expanded]");
  await expect(toolToggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByTestId("tool-row").locator('[role="region"]')).toHaveCount(0);

  // 消息随步骤体下移：标题在助手正文之前，展开只插入过程行。
  const shift =
    (await assistant.evaluate((element) => (element as HTMLElement).offsetTop)) - messageTop;
  expect(shift).toBeGreaterThan(8);

  await group.locator("button[aria-expanded]").click();
  await expect(page.getByTestId("tool-row")).toHaveCount(0);
  await expect(page.getByTestId("message-row")).toHaveCount(2);
});

test("运行中标题是相位、动作行才扫光；减少动效后动作行静止且计时仍在", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v2-groups-live", "e2e/fixtures/s1-cancel-long.json");
  await open(page, sessionId);

  await page.getByTestId("composer-input").fill("跑一个长命令");
  await page.getByTestId("composer-send").click();

  const group = page
    .locator('[data-testid="turn-group"][data-running="true"]')
    .last();
  await expect(group).toBeVisible({ timeout: 15_000 });
  const title = group.getByTestId("turn-group-title");
  // 轮次标题只承载相位；具体动作（正在运行命令 / 正在思考）留给展开后的动作行。
  await expect(title).toHaveText("执行中", { timeout: 15_000 });

  // 共享扫光时钟：唯一 animation 在活跃轮根容器 turn-block 上，四处只消费继承的 --sweep-phase。
  const host = group.locator("xpath=..");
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

  const phaseStyle = await computed(title, [
    "animation-name",
    "background-clip",
    "-webkit-background-clip",
    "color",
  ]);
  expect(phaseStyle["animation-name"]).toBe("none");
  // 相位标题也消费共享时钟扫光（UAT-B3）：自身不声明 animation，只吃继承的 --sweep-phase。
  expect(
    `${phaseStyle["background-clip"]}${phaseStyle["-webkit-background-clip"]}`,
  ).toContain("text");
  expect(phaseStyle["color"]).toBe("rgba(0, 0, 0, 0)");

  // 图标不跟着标题扫，自身不挂 animation。
  const icon = group.getByTestId("turn-group-icon");
  const iconStyle = await computed(icon, ["animation-name", "background-clip"]);
  expect(iconStyle["animation-name"]).toBe("none");
  expect(iconStyle["background-clip"]).not.toContain("text");

  // 同一时刻：根容器与后代解析到同一个 --sweep-phase（四处同相）。
  const phases = await group.evaluate((node) => {
    const block = node.parentElement as HTMLElement;
    const members = Array.from(
      block.querySelectorAll<HTMLElement>(
        '[data-testid="turn-group-title"], [data-testid="turn-group-icon"], [data-testid="kapok-sweep"], [data-testid$="-summary"], [data-testid$="-icon"]',
      ),
    );
    const read = (el: Element) => getComputedStyle(el).getPropertyValue("--sweep-phase").trim();
    return {
      root: read(block),
      values: members.map(read),
    };
  });
  expect(phases.root).not.toBe("");
  for (const value of phases.values) expect(value).toBe(phases.root);

  // 展开轮次：动作行才是「正在运行命令」，流光只给它，且只亮动词。
  const toggle = group.locator("button[aria-expanded]");
  if ((await toggle.getAttribute("aria-expanded")) === "false") await toggle.click();
  const liveStep = page.getByTestId("tool-row").last().getByTestId("tool-row-summary");
  await expect(liveStep).toContainText("正在运行命令", { timeout: 15_000 });
  const shimmer = liveStep.locator(".status-shimmer");
  await expect(shimmer).toHaveText("正在运行命令");
  const stepStyle = await computed(shimmer, ["background-clip", "-webkit-background-clip"]);
  expect(`${stepStyle["background-clip"]}${stepStyle["-webkit-background-clip"]}`).toContain(
    "text",
  );

  // 画布内只有一个承载相位的元素：没有第二条状态行。
  await expect(page.getByTestId("composer-status")).toHaveCount(0);
  expect(await page.getByTestId("turn-group-title").count()).toBe(
    await page.getByTestId("turn-group").count(),
  );

  // prefers-reduced-motion：扫光静止，但计时与「···」还在。
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect
    .poll(async () => (await computed(host, ["animation-name"]))["animation-name"])
    .toBe("none");
  await expect
    .poll(async () => (await computed(shimmer, ["background-image"]))["background-image"])
    .toBe("none");
  expect((await computed(shimmer, ["color"]))["color"]).toBe(await token(page, "--fg-muted"));
  // 相位标题跟着退回静态文字（UAT-B3），不再透出扫光渐变。
  await expect
    .poll(async () => (await computed(title, ["background-image"]))["background-image"])
    .toBe("none");
  expect((await computed(title, ["color"]))["color"]).toBe(await token(page, "--fg-secondary"));
  await expect(group.getByTestId("turn-group-meta")).toContainText("···");

  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.getByTestId("composer-stop").click().catch(() => undefined);
  await expect(page.getByTestId("composer-send")).toBeVisible({ timeout: 20_000 });

  // 停下后交互收口：等总标题自动收起（500ms grace），再展开看轮标题。
  const endedInteraction = page.getByTestId("interaction-group").last();
  await expect(endedInteraction).toHaveAttribute("data-state", "done", { timeout: 10_000 });
  await expect(endedInteraction.getByTestId("interaction-title")).toHaveAttribute(
    "aria-expanded",
    "false",
    { timeout: 10_000 },
  );
  await endedInteraction.getByTestId("interaction-title").click();

  // 停下来的轮标题不再动画，回到中性灰。
  const ended = page.getByTestId("turn-group").last();
  await expect(ended).toHaveAttribute("data-running", "false");
  const endedTitle = ended.getByTestId("turn-group-title");
  expect((await computed(endedTitle, ["animation-name"]))["animation-name"]).toBe("none");
  expect(
    (await computed(ended.locator("xpath=.."), ["animation-name"]))["animation-name"],
  ).toBe("none");
  expect((await computed(endedTitle, ["color"]))["color"]).toBe(await token(page, "--fg-secondary"));
});

test("子行图标对齐步骤体竖轴，展开体无引导线", async ({ page, request }) => {
  const { sessionId } = await seed(request, "ws-v2-groups-axis", "e2e/fixtures/v1-visual.json");
  await runTurn(request, sessionId);
  await open(page, sessionId);
  await page.getByTestId("interaction-title").last().click();

  const block = page.getByTestId("turn-block").last();
  await block.getByTestId("turn-group").locator("button[aria-expanded]").click();
  const region = block.locator('[role="region"]').first();
  await expect(region).toBeVisible();
  expect((await computed(region, ["border-left-width"]))["border-left-width"]).toBe("0px");
  // 动作行在步骤里：展开步骤才量得到子行图标。
  await expandSteps(page);
  const stepBody = block.getByTestId("step-body").first();
  await expect(stepBody).toBeVisible();
  expect((await computed(stepBody, ["border-left-width"]))["border-left-width"]).toBe("0px");

  const icons = block.locator('[data-testid$="-row-icon"]');
  expect(await icons.count()).toBeGreaterThanOrEqual(2);
  const lefts: number[] = [];
  for (let index = 0; index < (await icons.count()); index += 1) {
    lefts.push(
      await icons.nth(index).evaluate((element) => element.getBoundingClientRect().left),
    );
  }
  // 同一缩进轴：图标左缘彼此对齐（±1px），且落在步骤体里（有内缩，不靠引导线）。
  expect(Math.max(...lefts) - Math.min(...lefts)).toBeLessThanOrEqual(1);
  const stepLeft = await stepBody.evaluate((element) => element.getBoundingClientRect().left);
  expect(Math.min(...lefts)).toBeGreaterThan(stepLeft + 1);
  // 消息不在竖轴上（不依赖引导线，仅靠缩进对齐）。
  const messageLeft = await page
    .getByTestId("message-row")
    .last()
    .evaluate((element) => element.getBoundingClientRect().left);
  expect(Math.abs(messageLeft - Math.min(...lefts))).toBeGreaterThan(1);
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
  // 历史交互默认收起：先展开，轮标题才在画布上。
  for (const title of await page.getByTestId("interaction-title").all()) {
    if ((await title.getAttribute("aria-expanded")) === "false") await title.click();
  }

  const group = page.getByTestId("turn-group").last();
  await expect(group).toBeVisible();
  expect((await computed(group, ["position"]))["position"]).not.toMatch(/sticky|fixed/);

  const scroller = page.getByTestId("canvas-scroll");
  const before = await group.evaluate((element) => element.getBoundingClientRect().top);
  const { initial, max } = await scroller.evaluate((element) => ({
    initial: element.scrollTop,
    max: element.scrollHeight - element.clientHeight,
  }));
  expect(max).toBeGreaterThan(32);
  const target = initial > 40 ? initial - 40 : Math.min(max, 40);
  const applied = await scroller.evaluate((element, top) => {
    element.scrollTop = top;
    return element.scrollTop;
  }, target);
  const scrolled = applied - initial;
  expect(Math.abs(scrolled)).toBeGreaterThan(32);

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
