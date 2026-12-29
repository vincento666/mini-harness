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

function blend(
  top: [number, number, number],
  under: [number, number, number],
  alpha: number,
): [number, number, number] {
  const mix = (a: number, b: number) => Math.round(a * alpha + b * (1 - alpha));
  return [mix(top[0], under[0]), mix(top[1], under[1]), mix(top[2], under[2])];
}

const dark = block(':root[data-theme="dark"]');
const light = block(':root[data-theme="light"]');
const shellCss = readFileSync(join(SRC, "shell.css"), "utf8");

function tokenVars(selector: string): Record<string, string> {
  const vars: Record<string, string> = {};
  for (let index = css.indexOf(selector); index >= 0; index = css.indexOf(selector, index + 1)) {
    const open = css.indexOf("{", index);
    const close = css.indexOf("}", open);
    for (const match of css.slice(open + 1, close).matchAll(/--([a-z0-9-]+):\s*([^;]+);/g)) {
      vars[match[1]!] = match[2]!.trim();
    }
  }
  return vars;
}

function tokenRgb(vars: Record<string, string>, name: string): [number, number, number] {
  let value = vars[name];
  if (value === undefined) throw new Error(`缺 --${name}`);
  for (;;) {
    const alias = /^var\(--([a-z0-9-]+)\)$/.exec(value);
    if (alias === null) break;
    value = vars[alias[1]!];
    if (value === undefined) throw new Error(`缺 --${alias[1]}`);
  }
  const parts = value.split(/\s+/).map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) throw new Error(`--${name} 不是三元组：${value}`);
  return [parts[0]!, parts[1]!, parts[2]!];
}

function ruleBody(source: string, selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`${escaped}\\s*\\{([^}]*)\\}`).exec(source)?.[1] ?? "";
}

describe("侧栏新会话按钮对比度与间距", () => {
  it.each([
    ["dark", ':root[data-theme="dark"]'],
    ["light", ':root[data-theme="light"]'],
  ])("%s 主题 .new-session-btn 文字与背景 ≥ 4.5:1", (name, selector) => {
    const body = ruleBody(shellCss, ".new-session-btn");
    const background = /background:\s*rgb\(var\(--([a-z0-9-]+)\)\)/.exec(body);
    expect(background, ".new-session-btn 背景必须走主题 token").not.toBeNull();
    const vars = { ...tokenVars(":root {"), ...tokenVars(selector) };
    const value = ratio(tokenRgb(vars, "label-primary"), tokenRgb(vars, background![1]!));
    expect(value, `${name} .new-session-btn 对比度只有 ${value.toFixed(2)}:1`).toBeGreaterThanOrEqual(4.5);
  });

  it("新会话与日程入口总间距 10px（.sched-plain margin-top 4px）", () => {
    expect(ruleBody(shellCss, ".sched-plain")).toMatch(/margin-top:\s*4px/);
  });
});

describe("主题对比度（WCAG AA 普通文本 4.5:1）", () => {
  it.each([
    ["dark", dark],
    ["light", light],
  ])("%s 的次级与更次级文本对背景 ≥ 4.5", (theme, values) => {
    const background = values["950"];
    const dense = blend(values["900"], background, 0.5);
    expect(background, `${theme} 缺 --n-950`).toBeDefined();
    for (const shade of ["500", "600"]) {
      const color = values[shade];
      expect(color, `${theme} 缺 --n-${shade}`).toBeDefined();
      for (const [name, surface] of [
        ["页面底", background],
        ["列表/卡片（--n-900 半透明叠加）", dense],
      ] as const) {
        const value = ratio(color, surface);
        expect(
          value,
          `${theme} --n-${shade} 对${name}只有 ${value.toFixed(2)}:1`,
        ).toBeGreaterThanOrEqual(4.5);
      }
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
