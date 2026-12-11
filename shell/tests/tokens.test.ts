import { readFileSync } from "node:fs";
import { join } from "node:path";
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

  it.each(themes)("%s 主题的画布与前景别名不漂移", (_name, t) => {
    expect(t.resolve("surface")).toBe(t.resolve("n-950"));
    expect(t.resolve("fg")).toBe(t.resolve("n-100"));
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

describe("字体基线", () => {
  it("声明系统无衬线栈并由 body 引用", () => {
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
