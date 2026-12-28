import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(process.cwd(), "src", "index.css"), "utf8");
const shell = readFileSync(join(process.cwd(), "src", "shell.css"), "utf8");

/** 取 `selector` 首次出现处的规则体（组合选择器时取整条规则）。 */
function ruleBody(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`(?:^|\\n)\\s*${escaped}\\s*[,{]`).exec(css);
  if (match === null) throw new Error(`找不到规则：${selector}`);
  const open = css.indexOf("{", match.index);
  const close = css.indexOf("}", open);
  return css.slice(open + 1, close);
}

const SHIMMER_CLASSES = [".status-shimmer", ".icon-sweep", ".kapok-sweep"] as const;

function themeVars(selector: string): Map<string, string> {
  const start = css.indexOf(selector);
  if (start < 0) throw new Error(`找不到主题块：${selector}`);
  const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
  const vars = new Map<string, string>();
  for (const match of body.matchAll(/--([a-z0-9-]+):\s*([^;]+);/g)) {
    vars.set(match[1], match[2].trim());
  }
  return vars;
}

function rgbOf(vars: Map<string, string>, name: string): [number, number, number] {
  const value = vars.get(name);
  if (value === undefined) throw new Error(`缺 --${name}`);
  const alias = /^var\(--([a-z0-9-]+)\)$/.exec(value);
  if (alias !== null) return rgbOf(vars, alias[1]);
  const parts = value.split(/\s+/).map(Number);
  if (parts.length !== 3 || parts.some((part) => Number.isNaN(part))) {
    throw new Error(`--${name} 不是三元组：${value}`);
  }
  return [parts[0], parts[1], parts[2]];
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

describe("状态扫光样式（共享时钟）", () => {
  it("注册可继承的 --sweep-phase 属性，唯一时钟在 .sweep-host", () => {
    expect(css).toMatch(
      /@property\s+--sweep-phase\s*\{[^}]*syntax:\s*"<percentage>";[^}]*inherits:\s*true;[^}]*initial-value:\s*100%;/,
    );
    expect(ruleBody(".sweep-host")).toMatch(
      /animation:\s*sweep-phase\s+var\(--motion-sweep\)\s+linear\s+infinite/,
    );
    // 时长本身收在 token 层，时钟仍是 1.6s（改时长只改 index.css 一处）。
    expect(css).toMatch(/--motion-sweep:\s*1\.6s;/);
    expect(css).toMatch(
      /@keyframes\s+sweep-phase\s*\{\s*from\s*\{\s*--sweep-phase:\s*100%;\s*\}\s*to\s*\{\s*--sweep-phase:\s*-100%;\s*\}\s*\}/,
    );
  });

  it("三个扫光类只消费 var(--sweep-phase)，不各自声明 animation", () => {
    for (const selector of SHIMMER_CLASSES) {
      const body = ruleBody(selector);
      expect(body, selector).not.toMatch(/animation\s*:/);
      expect(body, selector).toContain("var(--sweep-phase)");
    }
    expect(ruleBody(".status-shimmer")).toMatch(/background-clip:\s*text/);
  });

  it("渐变端点只引用中性 token，规则体内无十六进制", () => {
    const allowed = new Set(["fg-muted", "fg-secondary"]);
    for (const selector of SHIMMER_CLASSES) {
      const body = ruleBody(selector);
      expect(body, selector).not.toMatch(/#[0-9a-fA-F]{3,8}/);
      for (const match of body.matchAll(/rgb\(var\(--([a-z0-9-]+)\)\)/g)) {
        expect(allowed.has(match[1]), `${selector} 用了 --${match[1]}`).toBe(true);
      }
    }
  });

  it("reduced-motion 停钟并把四处退回静态", () => {
    const start = css.indexOf("@media (prefers-reduced-motion: reduce)");
    expect(start).toBeGreaterThanOrEqual(0);
    const reduced = css.slice(start);
    expect(reduced).toMatch(/\.sweep-host\s*\{[^}]*animation:\s*none;[^}]*--sweep-phase:\s*100%;/);
    expect(reduced).toMatch(
      /\.status-shimmer\s*\{[^}]*background-image:\s*none;[^}]*color:\s*rgb\(var\(--fg-muted\)\)/,
    );
    expect(reduced).toMatch(/\.icon-sweep\s*\{[^}]*mask-image:\s*none/);
    expect(reduced).toMatch(/\.kapok-sweep\s*\{\s*display:\s*none/);
  });

  it.each(["dark", "light"])("%s 主题两端对画布底 ≥ 4.5", (name) => {
    const vars = themeVars(`:root[data-theme="${name}"]`);
    const surface = rgbOf(vars, "surface");
    for (const token of ["fg-muted", "fg-secondary"]) {
      const value = ratio(rgbOf(vars, token), surface);
      expect(value, `${name} --${token} 只有 ${value.toFixed(2)}:1`).toBeGreaterThanOrEqual(4.5);
    }
  });
});

const shellRule = (selector: string): string => {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = new RegExp(`(?:^|\\n)\\s*${escaped}\\s*[,{]`).exec(shell);
  if (match === null) throw new Error(`找不到规则：${selector}`);
  const open = shell.indexOf("{", match.index);
  return shell.slice(open + 1, shell.indexOf("}", open));
};

describe("执行态流光（壳层，UAT-B3/B5）", () => {
  it("composer 上边框只在执行中跑流光，idle 是静态细线", () => {
    const idle = shellRule(".composer-card::before");
    expect(idle).not.toMatch(/animation\s*:/);
    expect(idle).toContain("var(--border-l2)");

    const running = shellRule('.composer-card[data-running="true"]::before');
    expect(running).toMatch(/animation:\s*brand-flow\s+4\.6s/);
    expect(running).toContain("background-size");
  });

  it("相位信息、步骤标题、交互总标题都与动作行共用同一个扫光时钟", () => {
    for (const selector of [
      '.turn[data-state="running"] .turn-title',
      '.sgroup[data-state="running"] .sgroup-title',
      '.interaction[data-state="running"] .interaction-title',
    ]) {
      const body = shellRule(selector);
      expect(body, selector).toContain("var(--sweep-phase)");
      expect(body, selector).toContain("background-clip: text");
    }
  });

  it("减少动效时三处标题退回静态、composer 不跑流光", () => {
    const start = shell.indexOf("@media (prefers-reduced-motion: reduce)");
    expect(start).toBeGreaterThanOrEqual(0);
    const reduced = shell.slice(start);
    expect(reduced).toMatch(
      /\.turn\[data-state="running"\] \.turn-title[\s\S]*?\.interaction\[data-state="running"\] \.interaction-title\s*\{[^}]*background-image:\s*none/,
    );
    expect(reduced).toMatch(/\.composer-card\[data-running="true"\]::before\s*\{[^}]*animation:\s*none/);
  });
});
