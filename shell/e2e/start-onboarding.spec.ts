// 启动引导 E2E：两套互斥模式（预设只填 token / 自定义）、宿主存 token、模型列表拉取与回落。
// 用例有先后依赖（宿主是同一个进程）：前面的用例不写 provider，写 provider 的放在后面。
import { readFileSync, statSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const SETTINGS_KEY = "shell:settings:1";
const CONFIG_FILE = ".e2e-start/config/providers.json";
const CUSTOM_TOKEN = "sk-custom-e2e-123";
const PRESET_TOKEN = "sk-preset-e2e-456";

const auth = { Authorization: `Bearer ${WEB_TOKEN}` };

async function seedSettings(page: Page, settings: unknown): Promise<void> {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [SETTINGS_KEY, JSON.stringify(settings)] as const,
  );
}

async function listProviders(page: Page): Promise<{
  providers: Array<{ id: string; has_token: boolean; mode: string; base_url: string }>;
  default_provider_id: string | null;
}> {
  const response = await page.request.get("/api/providers", { headers: auth });
  return (await response.json()) as never;
}

async function expectFooterRow(page: Page): Promise<void> {
  const submit = await page.getByTestId("provider-submit").boundingBox();
  const skip = await page.getByTestId("start-skip").boundingBox();
  const dialog = await page.getByTestId("start-dialog").boundingBox();
  expect(submit).not.toBeNull();
  expect(skip).not.toBeNull();
  expect(dialog).not.toBeNull();
  // 横向：两按钮中心同一行，且「稍后」在主按钮右侧。
  const submitCenter = submit!.y + submit!.height / 2;
  const skipCenter = skip!.y + skip!.height / 2;
  expect(Math.abs(submitCenter - skipCenter)).toBeLessThanOrEqual(2);
  expect(skip!.x).toBeGreaterThan(submit!.x + submit!.width);
  // 整组居中：合并后的左右留白近似相等。
  const left = submit!.x - dialog!.x;
  const right = dialog!.x + dialog!.width - (skip!.x + skip!.width);
  expect(Math.abs(left - right)).toBeLessThanOrEqual(8);
}

test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test("首开直接显示连接模型服务；预设只要 token，没有环境变量名输入", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByTestId("app-ready")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expect(page.getByTestId("token-modal")).toHaveCount(0);
  await expect(page.getByTestId("start-dialog")).toContainText("连接模型服务");
  await expectFooterRow(page);

  // 遮罩必须是真磨砂：computed backdrop-filter 不能是 none（只写 class 不生效会红）。
  const scrim = await page.getByTestId("dialog-scrim").evaluate((element) => {
    const style = getComputedStyle(element);
    const parts = style.backgroundColor.match(/rgba?\(([^)]+)\)/)?.[1].split(",").map(Number);
    return {
      alpha: parts !== undefined && parts.length === 4 ? parts[3] : 1,
      blur: style.backdropFilter,
    };
  });
  // 遮罩必须不透明：底层会话区/侧栏不能透出。
  expect(scrim.alpha).toBe(1);
  expect(scrim.blur).toBe("none");

  // 默认预设 DeepSeek：端点写死、只收 token。
  await expect(page.getByTestId("provider-mode-preset")).toHaveAttribute("data-active", "true");
  await expect(page.getByTestId("provider-preset-deepseek")).toHaveAttribute(
    "aria-checked",
    "true",
  );
  // 预设卡只列宿主接受的三个预设：自定义端点走「自定义」模式，列在这里会被宿主 400。
  await expect(
    page.getByTestId("provider-preset-cards").locator('[role="radio"]'),
  ).toHaveText(["DeepSeek", "OpenRouter", "OpenAI"]);
  // 预设卡与表单头都用品牌 mark。
  await expect(
    page.getByTestId("provider-preset-deepseek").locator('[data-testid="provider-icon"]'),
  ).toHaveAttribute("data-brand", "deepseek");
  await expect(page.getByTestId("provider-endpoint")).toHaveText(
    "将连接到 https://api.deepseek.com",
  );
  await expect(page.getByTestId("provider-token")).toHaveAttribute("type", "password");
  await expect(page.getByTestId("provider-token")).toHaveAttribute(
    "placeholder",
    "填写服务商提供的 API Key",
  );
  await expect(page.getByTestId("provider-base-url")).toHaveCount(0);
  await expect(page.getByTestId("provider-model")).toHaveCount(0);
  await expect(page.getByTestId("provider-api-key-env")).toHaveCount(0);

  // 高级默认收起；只有代理，没有可改的 base_url，也没有端点写死的说明。
  await expect(page.getByTestId("provider-advanced-toggle")).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  await expect(page.getByTestId("provider-advanced")).toHaveCount(0);
  await page.getByTestId("provider-advanced-toggle").click();
  await expect(page.getByTestId("provider-advanced-toggle")).toHaveAttribute(
    "aria-expanded",
    "true",
  );
  await expect(page.getByTestId("provider-proxy")).toBeVisible();
  await expect(page.getByTestId("provider-advanced")).toContainText("代理地址");
  await expect(page.getByTestId("provider-advanced")).not.toContainText("base_url");
  // chevron 是内联 SVG（16px、1.5 stroke），展开时旋转 90°。
  const chevron = page.getByTestId("provider-advanced-toggle").locator("svg");
  await expect(chevron).toHaveAttribute("width", "16");
  await expect(chevron).toHaveAttribute("stroke-width", "1.5");
  await expect(chevron).toHaveClass(/rotate-90/);

  // 关闭按钮按 DSH 的 24 口径：24×24、radius 8、hover 有底色、键盘 focus 有描边。
  const close = page.getByTestId("start-close");
  const box = await close.boundingBox();
  expect(box?.width).toBe(24);
  expect(box?.height).toBe(24);
  expect(await close.evaluate((el) => getComputedStyle(el).borderRadius)).toBe("8px");
  const resting = await close.evaluate((el) => getComputedStyle(el).backgroundColor);
  await close.hover();
  await expect
    .poll(() => close.evaluate((el) => getComputedStyle(el).backgroundColor))
    .not.toBe(resting);
  // 键盘焦点环：从卡片标题 Tab 进关闭按钮。
  await page.locator("#start-title").click();
  await page.keyboard.press("Tab");
  await expect(close).toBeFocused();
  const ring = await close.evaluate((el) => {
    const style = getComputedStyle(el);
    return {
      visible: el.matches(":focus-visible"),
      width: style.outlineWidth,
      style: style.outlineStyle,
      offset: style.outlineOffset,
    };
  });
  expect(ring).toEqual({ visible: true, width: "2px", style: "solid", offset: "2px" });

  // 稍后：关掉引导后仍是可用的空壳，但保留「配置模型服务」入口。
  await page.getByTestId("start-skip").click();
  await expect(page.getByTestId("app-ready")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  await expect(page.getByTestId("configure-provider")).toBeVisible();

  // 没有 provider 时点 `+`：把宿主的 `--provider mock 需要 --fixture` 换成可读引导。
  await page.getByTestId("new-session-open").click();
  await expect(page.getByTestId("create-error")).toContainText("还没有配置模型服务");
  await expect(page.getByTestId("create-error")).not.toContainText("fixture");

  // 入口能把同一张引导叫回来，不需要刷新。
  await page.getByTestId("configure-provider").click();
  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await page.getByTestId("start-skip").click();
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
});

test("720 首开：遮罩背景模糊，按钮组横向居中", async ({ page }) => {
  await page.setViewportSize({ width: 720, height: 900 });
  await page.goto("/");

  await expect(page.getByTestId("start-dialog")).toBeVisible();
  const blur = await page
    .getByTestId("dialog-scrim")
    .evaluate((element) => getComputedStyle(element).backdropFilter);
  expect(blur).not.toBe("none");
  await expectFooterRow(page);
});

test("1214 首开：按钮组横向居中", async ({ page }) => {
  await page.setViewportSize({ width: 1214, height: 900 });
  await page.goto("/");

  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expectFooterRow(page);
});

test("切换预设清空已填 token，端点跟着换", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toBeVisible();

  await page.getByTestId("provider-token").fill("sk-draft-typed");
  await page.getByTestId("provider-preset-openrouter").click();

  await expect(page.getByTestId("provider-token")).toHaveValue("");
  await expect(page.getByTestId("provider-endpoint")).toHaveText(
    "将连接到 https://openrouter.ai/api/v1",
  );
});

test("保存失败显示宿主给的可读原因，不只写「保存失败」", async ({ page }) => {
  await page.route("**/api/providers", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 400,
      contentType: "application/json",
      body: JSON.stringify({
        error: {
          code: "INVALID_ARGUMENT",
          detail: "preset 只接受 deepseek / openai / openrouter",
        },
      }),
    });
  });
  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toBeVisible();

  await page.getByTestId("provider-token").fill("sk-abc");
  await page.getByTestId("provider-submit").click();

  await expect(page.getByTestId("provider-error")).toContainText("preset 只接受");
  await expect(page.getByTestId("provider-error")).not.toContainText("保存失败");
});

test("预设模式空 token 拒绝提交，且不建 provider", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toBeVisible();

  await page.getByTestId("provider-submit").click();

  await expect(page.getByTestId("provider-error")).toContainText("请填写 API Key");
  await expect(page.getByTestId("provider-models")).toHaveCount(0);
  expect((await listProviders(page)).providers).toHaveLength(0);
});

test("自定义与预设互斥：切模式清空另一侧", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toBeVisible();

  await page.getByTestId("provider-token").fill("draft-token");
  await page.getByTestId("provider-mode-custom").click();
  await expect(page.getByTestId("provider-mode-custom")).toHaveAttribute("data-active", "true");
  await expect(page.getByTestId("provider-preset-cards")).toHaveCount(0);
  await expect(page.getByTestId("provider-endpoint")).toHaveCount(0);
  await expect(page.getByTestId("provider-token")).toHaveValue("");
  await expect(page.getByTestId("provider-base-url")).toBeVisible();
  await expect(page.getByTestId("provider-model")).toBeVisible();

  await page.getByTestId("provider-base-url").fill("http://127.0.0.1:19431/v1");
  await page.getByTestId("provider-model").fill("draft-model");
  await page.getByTestId("provider-mode-preset").click();
  await expect(page.getByTestId("provider-base-url")).toHaveCount(0);
  await expect(page.getByTestId("provider-model")).toHaveCount(0);
  await expect(page.getByTestId("provider-token")).toHaveValue("");

  await page.getByTestId("provider-mode-custom").click();
  // 切回来是干净的：另一侧填过的端点没有被带过来。
  await expect(page.getByTestId("provider-base-url")).toHaveValue("");
  await expect(page.getByTestId("provider-model")).toHaveValue("");
});

test("旧 api_key_env 档案仍算已配置，启动引导不再出现", async ({ page }) => {
  await seedSettings(page, {
    profiles: [
      {
        name: "旧档案",
        provider: "deepseek",
        model: "deepseek-chat",
        base_url: "https://api.deepseek.com",
        api_key_env: "DEEPSEEK_API_KEY",
        proxy: "",
      },
    ],
    defaults: { preset: "standard" },
    display: { theme: "system", showCodes: false },
    notifications: { enabled: true },
  });
  await page.goto("/");

  await expect(page.getByTestId("app-ready")).toBeVisible();
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
});

test("无令牌首开：引导是首屏；自定义端点拉模型列表后保存，token 不落 localStorage", async ({
  page,
}) => {
  await page.addInitScript(() => localStorage.removeItem("minihns.web.token"));
  await page.goto("/");

  await expect(page.getByTestId("start-dialog")).toBeVisible();
  await expect(page.getByTestId("token-modal")).toHaveCount(0);
  // 首屏骨架按真实三栏铺满：宽度等于视口，侧栏标题行与真壳同高，收起引导时不跳变。
  const viewport = page.viewportSize();
  const backdrop = await page.getByTestId("start-backdrop").boundingBox();
  const skeletonHeader = await page.getByTestId("start-backdrop-header").boundingBox();
  expect(backdrop?.width).toBe(viewport?.width);
  expect(backdrop?.height).toBe(viewport?.height);
  // 还没有宿主令牌时，同一张卡片里补一个身份输入，不叠第二个窗口。
  await expect(page.getByTestId("provider-host-token")).toBeVisible();

  await page.getByTestId("provider-mode-custom").click();
  await page.getByTestId("provider-base-url").fill("http://127.0.0.1:19431/v1");
  await page.getByTestId("provider-model").fill("stub-model");
  await page.getByTestId("provider-token").fill(CUSTOM_TOKEN);
  await page.getByTestId("provider-host-token").fill(WEB_TOKEN);
  await page.getByTestId("provider-submit").click();

  await expect(page.getByTestId("provider-models")).toBeVisible();
  await expect(page.getByTestId("provider-models-source")).toHaveText(
    "已从模型服务获取模型列表",
  );
  const select = page.getByTestId("provider-model-select");
  await expect(select.locator("option")).toHaveText(["stub-model", "stub-model-2"]);
  await select.selectOption("stub-model-2");
  await page.getByTestId("provider-model-use").click();

  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  await expect(page.getByTestId("app-ready")).toBeVisible();

  // 骨架退场后侧栏标题行高度不变：引导前后是同一套三栏尺寸。
  const realHeader = await page.getByTestId("sidebar-header").boundingBox();
  expect(skeletonHeader?.height).toBe(realHeader?.height);

  const listed = await listProviders(page);
  expect(listed.providers).toHaveLength(1);
  expect(listed.providers[0]).toMatchObject({ mode: "custom", has_token: true });
  // 响应里只有 `has_token`，没有 token 字段、也没有值。
  expect(Object.keys(listed.providers[0]!)).not.toContain("token");
  expect(JSON.stringify(listed)).not.toContain(CUSTOM_TOKEN);

  // token 只在宿主：0600 文件里有，localStorage 与页面里没有。
  expect(statSync(CONFIG_FILE).mode & 0o777).toBe(0o600);
  expect(readFileSync(CONFIG_FILE, "utf8")).toContain(CUSTOM_TOKEN);
  const dump = await page.evaluate(() => JSON.stringify(localStorage));
  expect(dump).not.toContain(CUSTOM_TOKEN);
  expect(dump).not.toContain(PRESET_TOKEN);
  // 页面里也没有任何输入框带着这个值（token 不回显）。
  const values = await page
    .locator("input")
    .evaluateAll((nodes) => nodes.map((node) => (node as HTMLInputElement).value));
  expect(values).not.toContain(CUSTOM_TOKEN);
});

test("预设模式：模型列表拉不到时回落静态列表，仍能保存默认模型", async ({ page }) => {
  // 清掉上一条，回到「没有 provider」的首开条件（会话数仍是 0）。
  for (const provider of (await listProviders(page)).providers) {
    await page.request.delete(`/api/providers/${provider.id}`, { headers: auth });
  }
  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toBeVisible();

  await page.getByTestId("provider-token").fill(PRESET_TOKEN);
  await page.getByTestId("provider-submit").click();

  // 官方端点打不通时宿主会等满 5s 的拉取超时，再回落静态列表。
  await expect(page.getByTestId("provider-models")).toBeVisible({ timeout: 20_000 });
  // 不阻断保存，回落静态列表并说明原因。
  await expect(page.getByTestId("provider-models-source")).toHaveText(
    "暂时无法获取模型列表，已列出常用模型，可直接保存",
  );
  await expect(page.getByTestId("provider-models-detail")).toContainText("模型列表拉取失败");
  const select = page.getByTestId("provider-model-select");
  await expect(select.locator("option")).toContainText(["deepseek-chat", "deepseek-reasoner"]);
  await page.getByTestId("provider-model-use").click();

  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  const listed = await listProviders(page);
  expect(listed.providers).toHaveLength(1);
  expect(listed.providers[0]).toMatchObject({
    mode: "preset",
    base_url: "https://api.deepseek.com",
    has_token: true,
  });
});

test("单入口新建会话引用 provider，带 settings.defaults.workspace，不弹表单", async ({ page }) => {
  const { default_provider_id } = await listProviders(page);
  const workspace = `${process.cwd()}/.e2e-start/ws-default`;
  await seedSettings(page, {
    profiles: [],
    default_provider_id,
    defaults: { preset: "standard", workspace },
    display: { theme: "system", showCodes: false },
    notifications: { enabled: true },
  });
  const bodies: unknown[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/sessions") {
      bodies.push(request.postDataJSON());
    }
  });

  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  await page.getByTestId("new-session-open").click();

  await expect.poll(() => bodies.length, { timeout: 15_000 }).toBeGreaterThan(0);
  expect(bodies[0]).toEqual({
    sandbox: "workspace-write",
    approval: "ask",
    provider_id: default_provider_id,
    workspace,
  });
  await expect(page.getByTestId("new-session-dialog")).toHaveCount(0);
  await expect(page.getByTestId("session-canvas")).toBeVisible();
});

test("壳里没有 default_provider_id 时吸收宿主默认，新建不落技术错误", async ({ page }) => {
  const { default_provider_id } = await listProviders(page);
  // 换浏览器 / 清缓存后的形状：localStorage 里没有任何 provider 记录。
  await seedSettings(page, {
    profiles: [],
    defaults: { preset: "standard" },
    display: { theme: "system", showCodes: false },
    notifications: { enabled: true },
  });
  const bodies: unknown[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/sessions") {
      bodies.push(request.postDataJSON());
    }
  });

  await page.goto("/");
  await expect(page.getByTestId("start-dialog")).toHaveCount(0);
  // 默认 id 由壳从宿主记录吸收进 localStorage，之后新建才带得上 provider_id。
  await expect
    .poll(
      () =>
        page.evaluate((key) => {
          const raw = localStorage.getItem(key);
          return raw === null
            ? null
            : ((JSON.parse(raw) as { default_provider_id?: string }).default_provider_id ?? null);
        }, SETTINGS_KEY),
      { timeout: 15_000 },
    )
    .toBe(default_provider_id);

  await page.getByTestId("new-session-open").click();
  await expect.poll(() => bodies.length, { timeout: 15_000 }).toBeGreaterThan(0);
  expect(bodies[0]).toMatchObject({ provider_id: default_provider_id });
  await expect(page.getByTestId("create-error")).toHaveCount(0);
  await expect(page.getByTestId("session-canvas")).toBeVisible();
});

test("设置页：同一套两模式表单，token 不回显", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();

  await expect(page.getByTestId("settings-providers")).toBeVisible();
  await expect(page.getByTestId("provider-row")).toHaveCount(1);
  await expect(page.getByTestId("provider-token-state")).toHaveText("已保存密钥");
  await expect(page.getByTestId("settings-defaults")).toBeHidden();
  // 收起态没有任何密钥输入。
  expect(await page.locator('input[type="password"]').count()).toBe(0);

  await page.getByTestId("settings-tab-defaults").click();
  await expect(page.getByTestId("settings-defaults")).toBeVisible();
  await expect(page.getByTestId("settings-providers")).toBeHidden();
  await expect(page.getByTestId("defaults-workspace")).toHaveAttribute(
    "placeholder",
    "留空则自动创建",
  );

  await page.getByTestId("settings-tab-providers").click();
  await page.getByTestId("provider-edit").click();
  const token = page.getByTestId("provider-token");
  await expect(token).toHaveValue("");
  await expect(token).toHaveAttribute("placeholder", "已保存密钥，留空则继续使用");
  await expect(page.getByTestId("provider-mode-preset")).toBeVisible();
  await expect(page.getByTestId("provider-mode-custom")).toBeVisible();
  await expect(page.getByTestId("provider-advanced-toggle")).toBeVisible();
});

test("720 窄态可用", async ({ page }) => {
  await page.setViewportSize({ width: 720, height: 900 });
  await page.goto("/");

  await expect(page.getByTestId("app-ready")).toBeVisible();
  await expect(page.getByTestId("canvas-scroll")).toBeVisible();
  // 对齐原型窄屏态：≤720 收侧栏，改用顶栏按钮唤出。
  await expect(page.getByTestId("session-sidebar")).toBeHidden();
  await expect(page.getByTestId("sidebar-toggle")).toBeVisible();
});
