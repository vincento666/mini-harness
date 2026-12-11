import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(process.cwd(), "src");
const css = readFileSync(join(SRC, "index.css"), "utf8");

function block(selector: string): Record<string, [number, number, number]> {
  const start = css.indexOf(selector);
  if (start < 0) throw new Error(`找不到主题块：${selector}`);
  const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
  const values: Record<string, [number, number, number]> = {};
  for (const match of body.matchAll(/--n-(\d+):\s*(\d+)\s+(\d+)\s+(\d+)\s*;/g)) {
    values[match[1]] = [Number(match[2]), Number(match[3]), Number(match[4])];
  }
  return values;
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

const dark = block(':root[data-theme="dark"]');
const light = block(':root[data-theme="light"]');

describe("主题对比度（WCAG AA 普通文本 4.5:1）", () => {
  it.each([
    ["dark", dark],
    ["light", light],
  ])("%s 的次级与更次级文本对背景 ≥ 4.5", (theme, values) => {
    const background = values["950"];
    expect(background, `${theme} 缺 --n-950`).toBeDefined();
    for (const shade of ["500", "600"]) {
      const color = values[shade];
      expect(color, `${theme} 缺 --n-${shade}`).toBeDefined();
      const value = ratio(color, background);
      expect(value, `${theme} --n-${shade} 对 --n-950 只有 ${value.toFixed(2)}:1`).toBeGreaterThanOrEqual(4.5);
    }
  });
});

function componentSources(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) out.push(...componentSources(path));
    else if (path.endsWith(".tsx")) out.push(readFileSync(path, "utf8"));
  }
  return out;
}

describe("键盘焦点可见", () => {
  it("全局 :focus-visible 提供 2px 焦点环", () => {
    expect(css).toMatch(/:focus-visible\s*\{[^}]*outline:\s*2px solid/);
  });

  it("没有只写 outline-none 而无替代的控件", () => {
    const offenders = componentSources(SRC).filter((source) => source.includes("outline-none"));
    expect(offenders).toEqual([]);
  });
});
