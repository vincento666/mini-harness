import { describe, expect, it } from "vitest";
import { parseMarkdown, type Block } from "../../src/core/markdown";

function kinds(blocks: Block[]): string[] {
  return blocks.map((block) => block.kind);
}

describe("markdown 块级", () => {
  it("空行分块与段落合并", () => {
    const blocks = parseMarkdown("第一段\n还是第一段\n\n第二段");
    expect(kinds(blocks)).toEqual(["paragraph", "paragraph"]);
    const first = blocks[0];
    if (first.kind !== "paragraph") throw new Error("unreachable");
    expect(first.inlines).toEqual([{ kind: "text", text: "第一段 还是第一段" }]);
  });

  it("硬换行：两个空格与反斜杠", () => {
    const blocks = parseMarkdown("a  \nb\\\nc");
    expect(blocks[0]).toMatchObject({
      kind: "paragraph",
      inlines: [
        { kind: "text", text: "a" },
        { kind: "br" },
        { kind: "text", text: "b" },
        { kind: "br" },
        { kind: "text", text: "c" },
      ],
    });
  });

  it("ATX 标题与水平线", () => {
    const blocks = parseMarkdown("# 一\n\n### 三\n\n---\n\n####### 七个井号");
    expect(kinds(blocks)).toEqual(["heading", "heading", "hr", "paragraph"]);
    expect(blocks[0]).toMatchObject({ kind: "heading", level: 1 });
    expect(blocks[1]).toMatchObject({ kind: "heading", level: 3 });
    expect(blocks[3]).toMatchObject({
      kind: "paragraph",
      inlines: [{ kind: "text", text: "####### 七个井号" }],
    });
  });

  it("超过四级的标题夹到四级", () => {
    const blocks = parseMarkdown("##### 五\n\n###### 六");
    expect(blocks[0]).toMatchObject({ kind: "heading", level: 4 });
    expect(blocks[1]).toMatchObject({ kind: "heading", level: 4 });
  });

  it("围栏代码块：语言标签、未闭合、尾行不丢", () => {
    const closed = parseMarkdown("```ts\nconst a = 1;\n\nconst b = 2;\n```\n\n之后");
    expect(kinds(closed)).toEqual(["code", "paragraph"]);
    expect(closed[0]).toEqual({
      kind: "code",
      offset: 0,
      lang: "ts",
      text: "const a = 1;\n\nconst b = 2;",
      closed: true,
    });
    const open = parseMarkdown("说明\n\n```py\nprint(1)");
    expect(open[1]).toMatchObject({ kind: "code", lang: "py", text: "print(1)", closed: false });
    const noLang = parseMarkdown("```\nx\n```");
    expect(noLang[0]).toMatchObject({ kind: "code", lang: null });
  });

  it("围栏内的井号与横线不解析", () => {
    const blocks = parseMarkdown("```\n# not heading\n---\n```");
    expect(blocks).toHaveLength(1);
    expect(blocks[0]).toMatchObject({ kind: "code", text: "# not heading\n---" });
  });

  it("引用块逐行剥前缀后递归解析", () => {
    const blocks = parseMarkdown("> 引用一句\n> **引用两句**");
    expect(blocks).toHaveLength(1);
    const quote = blocks[0];
    if (quote.kind !== "quote") throw new Error("unreachable");
    expect(quote.blocks).toHaveLength(1);
    expect(quote.blocks[0]).toMatchObject({ kind: "paragraph" });
    const paragraph = quote.blocks[0];
    if (paragraph.kind !== "paragraph") throw new Error("unreachable");
    const dumped = JSON.stringify(paragraph.inlines);
    expect(dumped).toContain("引用一句");
    expect(dumped).toContain("引用两句");
  });

  it("有序与无序列表", () => {
    const unordered = parseMarkdown("- 一\n- 二\n- 三");
    expect(unordered[0]).toMatchObject({ kind: "list", ordered: false });
    if (unordered[0].kind !== "list") throw new Error("unreachable");
    expect(unordered[0].items).toHaveLength(3);

    const ordered = parseMarkdown("1. 一\n2. 二");
    expect(ordered[0]).toMatchObject({ kind: "list", ordered: true });
    if (ordered[0].kind !== "list") throw new Error("unreachable");
    expect(ordered[0].items).toHaveLength(2);
  });

  it("两级列表合并进同一项", () => {
    const blocks = parseMarkdown("- 父项\n  - 子项\n- 第二项");
    if (blocks[0].kind !== "list") throw new Error("unreachable");
    expect(blocks[0].items).toHaveLength(2);
    const nested = JSON.stringify(blocks[0].items[0]);
    expect(nested).toContain("父项");
    expect(nested).toContain("子项");
  });

  it("表格要求分隔行；缺分隔行回落段落", () => {
    const table = parseMarkdown("| 列一 | 列二 |\n| --- | --- |\n| a | b |");
    expect(table[0]).toMatchObject({ kind: "table" });
    if (table[0].kind !== "table") throw new Error("unreachable");
    expect(table[0].head).toHaveLength(2);
    expect(table[0].rows).toHaveLength(1);

    const notTable = parseMarkdown("| 列一 | 列二 |\n| a | b |");
    expect(kinds(notTable)).toEqual(["paragraph"]);
  });

  it("未知语法按文本保留", () => {
    const blocks = parseMarkdown("[[wiki]] 与 10~20 与 <b>粗</b>");
    expect(blocks[0]).toMatchObject({
      kind: "paragraph",
      inlines: [{ kind: "text", text: "[[wiki]] 与 10~20 与 <b>粗</b>" }],
    });
  });

  it("幂等：同一输入两次深相等", () => {
    const text = "# 标题\n\n- 一\n- **二**\n\n> 引用\n\n```js\nx\n```\n\n| a | b |\n| - | - |\n| 1 | 2 |";
    expect(parseMarkdown(text)).toEqual(parseMarkdown(text));
  });

  it("offset 随块前进（供渲染 key 使用）", () => {
    const blocks = parseMarkdown("a\n\nb\n\nc");
    const offsets = blocks.map((block) => block.offset);
    expect(offsets).toEqual([...offsets].sort((x, y) => x - y));
    expect(new Set(offsets).size).toBe(3);
  });
});

describe("markdown 行内", () => {
  it("粗体、斜体、删除线、行内码", () => {
    const blocks = parseMarkdown("**粗** _斜_ ~~删~~ `code`");
    expect(blocks[0]).toMatchObject({
      kind: "paragraph",
      inlines: [
        { kind: "strong", children: [{ kind: "text", text: "粗" }] },
        { kind: "text", text: " " },
        { kind: "em", children: [{ kind: "text", text: "斜" }] },
        { kind: "text", text: " " },
        { kind: "del", children: [{ kind: "text", text: "删" }] },
        { kind: "text", text: " " },
        { kind: "code", text: "code" },
      ],
    });
  });

  it("嵌套：粗体内斜体、链接内粗体", () => {
    const blocks = parseMarkdown("**外 *内* 外** 与 [**点**](https://x.dev)");
    const paragraph = blocks[0];
    if (paragraph.kind !== "paragraph") throw new Error("unreachable");
    expect(JSON.stringify(paragraph.inlines)).toContain('"kind":"em"');
    expect(paragraph.inlines[2]).toMatchObject({ kind: "link", label: "**点**" });
  });

  it("未闭合的标记按字面保留", () => {
    const blocks = parseMarkdown("**没闭合 与 `没闭合 与 ~~没闭合");
    expect(blocks[0]).toMatchObject({
      kind: "paragraph",
      inlines: [{ kind: "text", text: "**没闭合 与 `没闭合 与 ~~没闭合" }],
    });
  });

  it("链接三态与危险协议", () => {
    const blocks = parseMarkdown(
      "[外](https://x.dev) [内](docs/a.md#L3) [坏](javascript:alert(1)) [影](vbscript:msgbox(1)) [块](blob:https://x/1) 裸路径 docs/a.md",
    );
    const paragraph = blocks[0];
    if (paragraph.kind !== "paragraph") throw new Error("unreachable");
    const links = paragraph.inlines.filter((inline) => inline.kind === "link");
    expect(links).toEqual([
      { kind: "link", label: "外", target: { kind: "external", href: "https://x.dev" }, raw: "[外](https://x.dev)" },
      { kind: "link", label: "内", target: { kind: "file", path: "docs/a.md", line: 3 }, raw: "[内](docs/a.md#L3)" },
    ]);
    const text = paragraph.inlines
      .filter((inline) => inline.kind === "text")
      .map((inline) => (inline.kind === "text" ? inline.text : ""))
      .join("");
    expect(text).toContain("[坏](javascript:alert(1))");
    expect(text).toContain("[影](vbscript:msgbox(1))");
    expect(text).toContain("[块](blob:https://x/1)");
    expect(text).toContain("docs/a.md");
  });
});
