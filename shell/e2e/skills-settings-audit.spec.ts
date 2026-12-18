import { expect, test } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { ensureDir, shot } from "./evidence";

/**
 * 技能页截图（不进默认门禁，`playwright.config.ts` 的 testIgnore 排除）。
 *
 * 用途：`skill-config` change 的验收证据——设置 →「技能」页的层徽标、来源路径、
 * 启用开关、详情正文与导入入口。
 * 运行：`npx playwright test -c playwright.config.ts e2e/skills-settings-audit.spec.ts`
 * 产物：`docs/verification/skill-config-settings/`。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const OUT = "../docs/verification/skill-config-settings";
const VIEWPORT = { width: 1440, height: 900 };

function seedProjectSkill(): void {
  // 宿主 workspace 是 .e2e/ws-default，项目级技能就落在它的 .mini-harness/skills 下。
  const root = join(process.cwd(), ".e2e", "ws-default", ".mini-harness", "skills", "code-review");
  mkdirSync(root, { recursive: true });
  writeFileSync(
    join(root, "SKILL.md"),
    [
      "---",
      "name: code-review",
      "description: 对改动做一轮结构化评审：先读 diff，再按正确性、边界、可读性三段给结论。",
      "---",
      "",
      "# 代码评审",
      "",
      "1. 先读 `git diff`，列出改动面。",
      "2. 按「正确性 → 边界 → 可读性」三段给结论。",
      "3. 每条结论带文件与行号。",
    ].join("\n"),
    "utf-8",
  );
}

test.use({ viewport: VIEWPORT });
test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ page }) => {
  seedProjectSkill();
  ensureDir(OUT);
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

test("设置 → 技能：层徽标、来源、开关与导入入口", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("canvas-empty")).toBeVisible();

  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await page.getByTestId("settings-tab-skills").click();

  // 重新扫描：项目级技能是在页面之外落盘的，靠它进列表。
  await page.getByTestId("skills-rescan").click();
  await expect(page.getByTestId("skill-row").filter({ hasText: "code-review" })).toBeVisible();
  await expect(page.getByTestId("skill-row").filter({ hasText: "skill-creator" })).toBeVisible();

  await shot(page, OUT, `01-skills.png`);

  // 内置技能的详情：正文按需拉取，展开后是去 frontmatter 的 SKILL.md。
  const creator = page.getByTestId("skill-row").filter({ hasText: "skill-creator" });
  await creator.getByTestId("skill-detail-toggle").click();
  await expect(creator.getByTestId("skill-body")).toContainText("技能创建器");
  // 层徽标与技能正文取 label 梯级（tertiary / secondary）；写成不存在的
  // `--text-l2` / `--text-l3` 时颜色声明失效，会掉回继承的主色。
  const colorOf = (testId: string) =>
    creator.getByTestId(testId).evaluate((element) => getComputedStyle(element).color);
  expect(await colorOf("skill-layer")).toBe("rgb(173, 178, 184)");
  expect(await colorOf("skill-body")).toBe("rgb(207, 211, 214)");
  await shot(page, OUT, `02-skills-detail.png`);
});
