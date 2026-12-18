import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

/**
 * 出货 CSS 的 token 守卫：`var(--x)` 指向一个不存在的自定义属性时，整条声明
 * 在计算值阶段被丢弃，元素静默掉回继承值（2026-12-18 独立验收 I-4 的同类：
 * `--duration-fast`、`--font-mono`、`--text-l2` / `--text-l3` 都栽在这上面）。
 * token 只定义在 index.css；shell.css 编译后同域加载，两者共用一份 :root。
 */
function sourceOf(name: string): string {
  return readFileSync(new URL(`../src/${name}`, import.meta.url), "utf8");
}

/** 注释里出现的 `var(--x)` 只是说明文字，不参与级联，先剔掉。 */
function stripComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

describe("出货 CSS 的 token 引用", () => {
  const index = stripComments(sourceOf("index.css"));
  const shell = stripComments(sourceOf("shell.css"));

  it("每个 var() 都有定义，或带兜底值", () => {
    const defined = new Set([...index.matchAll(/(--[\w-]+)\s*:/g)].map((match) => match[1]));
    const usages = [...`${index}\n${shell}`.matchAll(/var\((--[\w-]+)\s*(,[^)]*)?\)/g)];
    // `--sidebar-width` / `--tree-depth` 是运行时由行内 style 赋的，靠兜底值成立。
    const undefinedUse = usages
      .filter((match) => !defined.has(match[1]) && match[2] === undefined)
      .map((match) => match[1]);
    expect([...new Set(undefinedUse)]).toEqual([]);
  });

  it("等宽族 token 以 monospace 收尾（代码块靠它才是等宽）", () => {
    const mono = /--font-mono:\s*([^;]+);/.exec(index);
    expect(mono).not.toBeNull();
    expect(mono![1]).toContain("monospace");
  });
});
