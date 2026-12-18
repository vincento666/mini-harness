import { expect, test, type Page } from "@playwright/test";

/** I-4 与 token 补齐的 computed 侧验证。 */
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const TURNS = "0123456789abcdef0123456789abcdef";
const TIMELINE = "eeee5555eeee5555eeee5555eeee5555";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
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

test("过渡时长与等宽/语义色 token 在 computed 上真的生效", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await open(page, TIMELINE);
  await expect(page.getByTestId("timeline-tick").first()).toBeVisible();
  const dash = await page.evaluate(() => {
    const node = document.querySelector<HTMLElement>(".timeline-dash");
    if (node === null) return null;
    const computed = getComputedStyle(node);
    return {
      duration: computed.transitionDuration,
      property: computed.transitionProperty,
      timing: computed.transitionTimingFunction,
    };
  });
  console.log("DASH_TRANSITION " + JSON.stringify(dash));
  expect(dash).not.toBeNull();
  expect(dash!.duration.split(", ").every((value) => value === "0.1s")).toBe(true);
  expect(dash!.property).toContain("width");

  await open(page, TURNS);
  await expect(page.getByTestId("turn-group").first()).toBeVisible();
  const chev = await page.evaluate(() => {
    const node = document.querySelector<HTMLElement>(".turn-chev");
    if (node === null) return null;
    const computed = getComputedStyle(node);
    return {
      duration: computed.transitionDuration,
      property: computed.transitionProperty,
    };
  });
  console.log("CHEV_TRANSITION " + JSON.stringify(chev));
  expect(chev!.duration.split(", ").every((value) => value === "0.1s")).toBe(true);

  // 7 处 `font-family: var(--font-mono)`：按规则需要的结构合成节点，读 computed 是否落到等宽族。
  const fonts = await page.evaluate(() => {
    const cases: Array<[string, string, string]> = [
      ["profile-path", `<div class="profile-path">/tmp/x</div>`, ".profile-path"],
      ["session-meta-code", `<div class="session-meta"><code>/tmp/x</code></div>`, ".session-meta code"],
      [
        "msg-body-code",
        `<div class="msg-row"><div class="msg-body"><code>/tmp/x</code></div></div>`,
        ".msg-body code",
      ],
      ["artifact-path", `<div class="artifact-path">/tmp/x</div>`, ".artifact-path"],
      ["step-code", `<div class="step-code">ls</div>`, ".step-code"],
      ["approval-code", `<div class="approval-desc"><code>ls</code></div>`, ".approval-desc code"],
      ["settings-card-desc", `<div class="settings-card-desc">ls</div>`, ".settings-card-desc"],
    ];
    const host = document.createElement("div");
    document.body.appendChild(host);
    const out: Record<string, string> = {};
    for (const [name, html, selector] of cases) {
      host.innerHTML = html;
      const node = host.querySelector<HTMLElement>(selector);
      out[name] = node === null ? "MISSING" : getComputedStyle(node).fontFamily;
    }
    // 两处自造色改走 label 梯级后的 computed 值
    host.innerHTML = `<span class="skill-layer">L4</span><div class="skill-body">说明</div>`;
    out["skill-layer.color"] = getComputedStyle(host.querySelector(".skill-layer")!).color;
    out["skill-body.color"] = getComputedStyle(host.querySelector(".skill-body")!).color;
    host.remove();
    return out;
  });
  console.log("TOKEN_COMPUTED " + JSON.stringify(fonts, null, 2));
  for (const [name, value] of Object.entries(fonts)) {
    if (name.endsWith(".color")) continue;
    expect(value, name).toMatch(/monospace/i);
  }
  expect(fonts["skill-layer.color"]).toBe("rgb(173, 178, 184)"); // --label-tertiary
  expect(fonts["skill-body.color"]).toBe("rgb(207, 211, 214)"); // --label-secondary
});
