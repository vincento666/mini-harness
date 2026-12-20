import { expect, test, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { ensureDir, shot } from "./evidence";

/**
 * 技能导入闭环（进默认门禁）：
 * - 说明是一句话、默认用户级；
 * - `.skill` 与 `.zip` 各导入一次，分别落到用户级与项目级；
 * - 三个负例拒收且文案可操作；
 * - 同名跨层冲突显式确认，取消后列表没有重复行。
 *
 * 证据截图：`E2E_EVIDENCE=1 npx playwright test e2e/skill-import.spec.ts`，
 * 产物落在 `docs/verification/skill-import-and-creator/`。
 */

const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const TOKEN_KEY = "minihns.web.token";
const OUT = "../docs/verification/skill-import-and-creator";
const VIEWPORT = { width: 1440, height: 900 };
const WORKSPACE = join(process.cwd(), ".e2e", "ws-default");

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let index = 0; index < 256; index += 1) {
    let value = index;
    for (let bit = 0; bit < 8; bit += 1) {
      value = (value & 1) === 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
    }
    table[index] = value >>> 0;
  }
  return table;
})();

function crc32(data: Buffer): number {
  let value = 0xffffffff;
  for (const byte of data) {
    value = CRC_TABLE[(value ^ byte) & 0xff]! ^ (value >>> 8);
  }
  return (value ^ 0xffffffff) >>> 0;
}

/** 造一个 stored（不压缩）zip：不引第三方依赖，跨平台可用。 */
function makeZip(entries: Array<{ path: string; text: string }>): Buffer {
  const local: Buffer[] = [];
  const central: Buffer[] = [];
  let offset = 0;
  for (const entry of entries) {
    const name = Buffer.from(entry.path, "utf-8");
    const data = Buffer.from(entry.text, "utf-8");
    const crc = crc32(data);
    const header = Buffer.alloc(30);
    header.writeUInt32LE(0x04034b50, 0);
    header.writeUInt16LE(20, 4);
    header.writeUInt16LE(0x0800, 6);
    header.writeUInt32LE(crc, 14);
    header.writeUInt32LE(data.length, 18);
    header.writeUInt32LE(data.length, 22);
    header.writeUInt16LE(name.length, 26);
    local.push(header, name, data);
    const record = Buffer.alloc(46);
    record.writeUInt32LE(0x02014b50, 0);
    record.writeUInt16LE(20, 4);
    record.writeUInt16LE(20, 6);
    record.writeUInt16LE(0x0800, 8);
    record.writeUInt32LE(crc, 16);
    record.writeUInt32LE(data.length, 20);
    record.writeUInt32LE(data.length, 24);
    record.writeUInt16LE(name.length, 28);
    record.writeUInt32LE(offset, 42);
    central.push(record, name);
    offset += header.length + name.length + data.length;
  }
  const centralSize = central.reduce((sum, chunk) => sum + chunk.length, 0);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(entries.length, 8);
  end.writeUInt16LE(entries.length, 10);
  end.writeUInt32LE(centralSize, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...local, ...central, end]);
}

function skillZip(name: string, description: string): Buffer {
  return makeZip([
    { path: `${name}/SKILL.md`, text: `---\nname: ${name}\ndescription: ${description}\n---\n\n正文\n` },
    { path: `${name}/scripts/run.py`, text: "print('ok')\n" },
  ]);
}

function seedProjectSkill(name: string, description: string): void {
  const root = join(WORKSPACE, ".mini-harness", "skills", name);
  mkdirSync(root, { recursive: true });
  writeFileSync(
    join(root, "SKILL.md"),
    `---\nname: ${name}\ndescription: ${description}\n---\n\n正文\n`,
    "utf-8",
  );
}

test.use({ viewport: VIEWPORT });
test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ page }) => {
  seedProjectSkill("shadow-demo", "项目里已有的同名技能");
  ensureDir(OUT);
  await page.addInitScript(
    ([key, value]) => localStorage.setItem(key, value),
    [TOKEN_KEY, WEB_TOKEN] as const,
  );
});

async function openSkills(page: Page): Promise<void> {
  await page.goto("/");
  await expect(page.getByTestId("canvas-empty")).toBeVisible();
  await page.getByTestId("profile-menu").click();
  await page.getByTestId("settings-open").click();
  await expect(page.getByTestId("settings-dialog")).toBeVisible();
  await page.getByTestId("settings-tab-skills").click();
  await page.getByTestId("skills-rescan").click();
  await expect(page.getByTestId("skill-row").filter({ hasText: "shadow-demo" })).toBeVisible();
}

async function upload(page: Page, name: string, buffer: Buffer): Promise<void> {
  await page.getByTestId("skill-import-file").setInputFiles({
    name,
    mimeType: "application/zip",
    buffer,
  });
}

test("说明是单句、默认用户级，'.skill' 与 '.zip' 分别落到两层", async ({ page }) => {
  await openSkills(page);

  const desc = page.getByTestId("skills-desc");
  const text = (await desc.textContent()) ?? "";
  expect(text).not.toContain("/");
  expect(text).not.toContain("~");
  expect(text.split("。").filter((part) => part.trim() !== "")).toHaveLength(1);
  expect(text.length).toBeLessThanOrEqual(60);
  // 钉语义要点：换一句 40 字但不同义的文案不能通过。
  expect(text).toContain("自动安装到所选层级");
  expect(text).toContain("手动");
  expect(text).toContain("重新扫描");
  await expect(page.getByTestId("skill-import-layer")).toHaveValue("user");
  await shot(page, OUT, "01-skills-panel.png");

  // 兼容别名 `.skill`，默认用户级。
  await upload(page, "alias-demo.skill", skillZip("alias-demo", "来自 .skill 的包"));
  await expect(page.getByTestId("skill-import-notice")).toContainText("用户级");
  const alias = page.getByTestId("skill-row").filter({ hasText: "alias-demo" });
  await expect(alias).toBeVisible();
  await expect(alias.getByTestId("skill-layer")).toHaveText("用户");
  await shot(page, OUT, "02-import-user.png");

  // 标准产物 `.zip`，项目级。
  await page.getByTestId("skill-import-layer").selectOption("project");
  await upload(page, "proj-demo.zip", skillZip("proj-demo", "来自 .zip 的包"));
  await expect(page.getByTestId("skill-import-notice")).toContainText("项目级");
  const project = page.getByTestId("skill-row").filter({ hasText: "proj-demo" });
  await expect(project.getByTestId("skill-layer")).toHaveText("项目");
  await shot(page, OUT, "03-import-project.png");
});

test("三个负例被拒，文案可操作且不含内部码", async ({ page }) => {
  await openSkills(page);

  const cases = [
    {
      file: "missing.zip",
      buffer: makeZip([{ path: "missing/notes.txt", text: "x" }]),
      expect: "SKILL.md",
    },
    {
      file: "bad-frontmatter.zip",
      buffer: makeZip([{ path: "bad-frontmatter/SKILL.md", text: "# 标题\n\n正文\n" }]),
      expect: "frontmatter",
    },
    {
      file: "bad-name.zip",
      buffer: makeZip([
        {
          path: "bad-name/SKILL.md",
          text: "---\nname: Bad Name\ndescription: x\n---\n正文\n",
        },
      ]),
      expect: "小写",
    },
  ];

  for (const item of cases) {
    await upload(page, item.file, item.buffer);
    const error = page.getByTestId("skill-import-error");
    await expect(error).toBeVisible();
    await expect(error).toContainText(item.expect);
    await expect(error).not.toContainText("INVALID_ARGUMENT");
    await expect(error).not.toContainText("SKILL_");
  }
  await shot(page, OUT, "04-import-rejected.png");
});

test("同名跨层冲突显式确认，取消后没有重复行", async ({ page }) => {
  await openSkills(page);
  const shadow = page.getByTestId("skill-row").filter({ hasText: "shadow-demo" });
  await expect(shadow).toHaveCount(1);
  await expect(shadow.getByTestId("skill-layer")).toHaveText("项目");

  await upload(page, "shadow-demo.zip", skillZip("shadow-demo", "用户级的新版本"));

  const conflict = page.getByTestId("skill-conflict");
  await expect(conflict).toBeVisible();
  await expect(page.getByTestId("skill-conflict-detail")).toContainText("项目级");
  await shot(page, OUT, "05-import-conflict.png");

  await page.getByTestId("skill-conflict-cancel").click();
  await expect(conflict).toBeHidden();
  await expect(page.getByTestId("skill-row").filter({ hasText: "shadow-demo" })).toHaveCount(1);
  await expect(shadow.getByTestId("skill-layer")).toHaveText("项目");
});
