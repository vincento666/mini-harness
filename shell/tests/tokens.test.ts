import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src", "index.css"), "utf8");

const SEMANTIC = [
  "surface",
  "surface-raised",
  "surface-hover",
  "line",
  "line-strong",
  "fg",
  "fg-secondary",
  "fg-muted",
] as const;

interface Theme {
  resolve: (name: string) => string;
  rgb: (name: string) => [number, number, number];
}

function theme(selector: string): Theme {
  const start = css.indexOf(selector);
  if (start < 0) throw new Error(`找不到主题块：${selector}`);
  const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
  const vars = new Map<string, string>();
  for (const match of body.matchAll(/--([a-z0-9-]+):\s*([^;]+);/g)) {
    vars.set(match[1], match[2].trim());
  }
  const resolve = (name: string): string => {
    const value = vars.get(name);
    if (value === undefined) throw new Error(`${selector} 缺 --${name}`);
    const alias = /^var\(--([a-z0-9-]+)\)$/.exec(value);
    return alias === null ? value : resolve(alias[1]);
  };
  const rgb = (name: string): [number, number, number] => {
    const parts = resolve(name).split(/\s+/).map(Number);
    if (parts.length !== 3 || parts.some((part) => Number.isNaN(part))) {
      throw new Error(`--${name} 不是三元组：${resolve(name)}`);
    }
    return [parts[0], parts[1], parts[2]];
  };
  return { resolve, rgb };
}

function luminance([r, g, b]: [number, number, number]): number {
  const channel = (value: number) => {
    const scaled = value / 255;
    return scaled <= 0.03928 ? scaled / 12.92 : Math.pow((scaled + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function ratio(fg: [number, number, number], bg: [number, number, number]): number {
  const a = luminance(fg);
  const b = luminance(bg);
  const [hi, lo] = a > b ? [a, b] : [b, a];
  return (hi + 0.05) / (lo + 0.05);
}

const themes = [
  ["dark", theme(':root[data-theme="dark"]')],
  ["light", theme(':root[data-theme="light"]')],
] as const;

describe("语义 token", () => {
  it.each(themes)("%s 主题八个语义变量完备", (_name, t) => {
    for (const token of SEMANTIC) expect(t.resolve(token), `缺 --${token}`).toBeTruthy();
  });

  it.each(themes)("%s 主题的前景别名不漂移", (_name, t) => {
    expect(t.resolve("fg")).toBe(t.resolve("n-100"));
  });

  it("暗色画布取 DSH 蓝灰，不是纯灰色阶别名", () => {
    // DSH 审计 P0（2026-12-16）：base/raised/border 三档一手值。
    const dark = theme(':root[data-theme="dark"]');
    expect(dark.resolve("surface")).toBe("21 21 23");
    expect(dark.resolve("surface-raised")).toBe("27 27 28");
    expect(dark.resolve("line")).toBe("44 44 46");
  });

  it.each(themes)("%s 主题 hover 底与画布底可区分", (_name, t) => {
    expect(t.resolve("surface-hover")).not.toBe(t.resolve("surface"));
  });
});

describe("语义 token 对比度（WCAG AA 普通文本 4.5:1）", () => {
  it.each(themes)("%s 主题次级与更次级文字可读", (name, t) => {
    const cases = [
      ["fg-muted", "surface"],
      ["fg-muted", "surface-hover"],
      ["fg-secondary", "surface"],
    ] as const;
    for (const [fg, bg] of cases) {
      const value = ratio(t.rgb(fg), t.rgb(bg));
      expect(value, `${name} --${fg} 对 --${bg} 只有 ${value.toFixed(2)}:1`).toBeGreaterThanOrEqual(
        4.5,
      );
    }
  });
});

/** DSH 审计 token 表（2026-12-16）新增的三个颜色 token。
 *
 * 这里**故意不设 AA 4.5 地板**：一手值本身达不到——白字对深色主题的 `--action-fill`
 * `#7aaaff` 只有约 2.3:1，浅色主题的 `--fg-caption` `#adb2b8` 对白底只有约 2.1:1。
 * 那是 DSH 的设计取舍，不是本仓库能自行「修正」的；要调整须人裁并同步 DSH 侧。
 * 所以判据只钉可回退的结构关系：成对存在、明暗互为反色、caption 确实是更弱的一档。
 */
describe("DSH 审计新增颜色 token", () => {
  const NEW_TOKENS = ["action-fill", "action-hover", "fg-caption"] as const;

  it.each(themes)("%s 主题三个 token 齐备", (_name, t) => {
    for (const token of NEW_TOKENS) {
      expect(t.resolve(token), `缺 --${token}`).toBeTruthy();
    }
  });

  it("action fill 与 hover 在明暗两主题互为反色", () => {
    const dark = theme(':root[data-theme="dark"]');
    const light = theme(':root[data-theme="light"]');
    expect(dark.resolve("action-fill")).toBe(light.resolve("action-hover"));
    expect(dark.resolve("action-hover")).toBe(light.resolve("action-fill"));
  });

  it.each(themes)("%s 主题的 caption 严格弱于 fg-muted", (name, t) => {
    const surface = t.rgb("surface");
    const caption = ratio(t.rgb("fg-caption"), surface);
    const muted = ratio(t.rgb("fg-muted"), surface);
    expect(caption, `${name} caption ${caption.toFixed(2)} 未弱于 muted ${muted.toFixed(2)}`).toBeLessThan(
      muted,
    );
    // 弱但可辨：与画布底至少拉开一档，避免退化成背景色。
    expect(caption, `${name} caption 对画布底只有 ${caption.toFixed(2)}:1`).toBeGreaterThanOrEqual(1.8);
  });

  it.each(themes)("%s 主题的主行动与画布底可区分", (_name, t) => {
    expect(t.resolve("action-fill")).not.toBe(t.resolve("surface"));
  });
});

describe("原型 token（docs/prototype/tokens.css）", () => {
  const raw = (name: string): string => {
    const match = new RegExp(`--${name}:\\s*([^;]+);`).exec(css);
    if (match === null) throw new Error(`缺 --${name}`);
    return match[1].trim();
  };

  /** 同名 token 的第二处定义。label-* 在文件里出现两次：先暗色块、后浅色块。 */
  const rawLast = (name: string): string => {
    const all = [...css.matchAll(new RegExp(`--${name}:\\s*([^;]+);`, "g"))];
    if (all.length === 0) throw new Error(`缺 --${name}`);
    return all[all.length - 1][1].trim();
  };

  /** 四档 label 与官方包的 bluish 阶逐项对应（浅色块在文件末尾，故取最后一处）。 */
  it("浅色四档 label 与官方包 theme token 一致", () => {
    // @deepseek-ai/dsh-client-ui-theme@0.3.0-rc.2 · src/styles/design-platform.css 浅色 body 块：
    // label-primary/secondary/tertiary/caption = bluish-1000/700/600/400。
    expect(rawLast("label-primary")).toBe("15 17 21"); // #0f1115
    expect(rawLast("label-secondary")).toBe("97 102 107"); // #61666b
    expect(rawLast("label-tertiary")).toBe("129 133 140"); // #81858c
    expect(rawLast("label-caption")).toBe("173 178 184"); // #adb2b8
  });

  it("暗色四档 label 不随浅色对齐回归", () => {
    // 同一官方包暗色块：bluish-50/300/400/600。
    expect(raw("label-primary")).toBe("249 250 251");
    expect(raw("label-secondary")).toBe("207 211 214");
    expect(raw("label-tertiary")).toBe("173 178 184");
    expect(raw("label-caption")).toBe("129 133 140");
  });

  it("暗色关键取值与原型一致", () => {
    const dark = theme(':root[data-theme="dark"]');
    expect(dark.rgb("surface")).toEqual([21, 21, 23]); // --bg-base #151517
    expect(dark.rgb("surface-raised")).toEqual([27, 27, 28]); // --bg-sidebar #1b1b1c
    expect(raw("layer-2")).toBe("44 44 46"); // --layer-2 #2c2c2e
    expect(raw("bubble")).toBe("44 44 46"); // --bubble #2c2c2e
    expect(dark.rgb("fg")).toEqual([249, 250, 251]); // --label-primary #f9fafb
    expect(dark.rgb("fg-secondary")).toEqual([207, 211, 214]); // --label-secondary
    expect(dark.rgb("fg-muted")).toEqual([173, 178, 184]); // --label-tertiary
    expect(raw("label-caption")).toBe("129 133 140"); // --label-caption
  });

  it("圆角 28、发丝描边与软阴影按原型取值", () => {
    expect(raw("radius-panel")).toBe("28px");
    expect(raw("hairline")).toContain("0.5px");
    expect(raw("border-l2")).toBe("rgba(255, 255, 255, 0.12)");
    expect(raw("elevation-soft")).toContain("0 4px 16px");
    expect(raw("elevation-prominent")).toContain("0 3px 8px");
  });

  it("正文 14/24", () => {
    const body = /body\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(body).toMatch(/font-size:\s*14px/);
    expect(body).toMatch(/line-height:\s*24px/);
  });
});

describe("字体基线", () => {  it("声明系统无衬线栈并由 body 引用", () => {
    expect(css).toMatch(/--font-sans:\s*[^;]+sans-serif;/);
    const body = /body\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(body).toMatch(/font-family:\s*var\(--font-sans\)/);
  });

  it("body 取语义画布与前景，不再直取色阶", () => {
    const body = /body\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(body).toMatch(/background-color:\s*rgb\(var\(--surface\)\)/);
    expect(body).toMatch(/color:\s*rgb\(var\(--fg\)\)/);
  });
});

/** `src` 下所有 .tsx 源文件（组件层是唯一写 utility 的地方）。 */
function sourceFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) return sourceFiles(full);
    return entry.name.endsWith(".tsx") ? [full] : [];
  });
}

/** 任意值只允许出现在「微观几何」里（半像素描边、DSH 一手内距、百分比上限）：
    这类值没有第二个消费点，抽成 token 只多一跳间接，故不纳入下面的扫描族。 */

describe("非颜色 token 层", () => {
  const FAMILIES = [
    "text-10",
    "text-11",
    "text-13",
    "text-code",
    "leading-code",
    "shadow-float",
    "shadow-panel",
    "shadow-modal",
    "z-local",
    "z-popover",
    "z-scrim",
    "z-drawer",
    "z-panel",
    "z-dialog",
    "motion-fast",
    "motion-sweep",
    "motion-copy",
    "width-dialog",
    "max-h-overlay",
  ];

  it("字号 / 行高 / 阴影 / 层级 / 动效 / 浮窗尺寸各有唯一声明", () => {
    for (const name of FAMILIES) {
      const hits = css.match(new RegExp(`--${name}:\\s*[^;]+;`, "g")) ?? [];
      expect(hits, `--${name} 应恰有一处声明`).toHaveLength(1);
    }
  });

  it("sweep 与 copy 的时长取 token，不再写裸值", () => {
    expect(css).toMatch(/animation:\s*sweep-phase\s+var\(--motion-sweep\)/);
    expect(css).toMatch(/animation:\s*copy-feedback\s+var\(--motion-copy\)/);
  });

  it("组件不再写任意字号 / 阴影 / 层级 / 圆角 / 行高 / 时长", () => {
    const arbitrary = /\b(?:text-\[\d|shadow-\[|z-\[\d|rounded-\[|leading-\[\d|duration-\[\d)/;
    const offenders: string[] = [];
    for (const file of sourceFiles(join(process.cwd(), "src"))) {
      const lines = readFileSync(file, "utf8").split("\n");
      lines.forEach((line, index) => {
        const match = arbitrary.exec(line);
        if (match !== null) {
          offenders.push(`${relative(process.cwd(), file)}:${index + 1} ${match[0]}`);
        }
      });
    }
    expect(
      offenders,
      "视觉值改走 index.css 的非颜色 token（text-10/11/13/code、leading-code、shadow-float/panel/modal、" +
        "z-local/popover/scrim/drawer/panel/dialog、duration-fast、w-dialog、max-h-overlay），" +
        "圆角与间距沿用 Tailwind 阶梯，不要再新增任意值",
    ).toEqual([]);
  });

  it("同值不同名的色阶直取已归一为语义 token", () => {
    // 这四个在原主题块里与语义 token 解析值完全相等，收敛后组件只认语义名。
    const collapsed = ["text-neutral-100", "bg-neutral-900", "bg-neutral-950", "border-neutral-700"];
    const offenders: string[] = [];
    for (const file of sourceFiles(join(process.cwd(), "src"))) {
      const lines = readFileSync(file, "utf8").split("\n");
      lines.forEach((line, index) => {
        for (const name of collapsed) {
          if (new RegExp(`(?<![-\\w])${name}(?![-\\w])`).test(line)) {
            offenders.push(`${relative(process.cwd(), file)}:${index + 1} ${name}`);
          }
        }
      });
    }
    expect(offenders, "改用 text-fg / bg-surface-raised / bg-surface / border-line-strong").toEqual([]);
  });
});
