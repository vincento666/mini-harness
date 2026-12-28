// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import MarkdownText from "../../src/components/MarkdownText";

afterEach(cleanup);

const openFile = vi.fn();

function renderMarkdown(text: string) {
  return render(<MarkdownText text={text} onOpenFile={openFile} />);
}

describe("MarkdownText", () => {
  it("渲染子集：标题、列表、强调、行内码、引用、水平线、代码块", () => {
    const { container } = renderMarkdown(
      "## 标题\n\n- 一\n- **二**\n\n**粗** _斜_ ~~删~~ `code`\n\n> 引用\n\n---\n\n```ts\nconst a = 1;\n```",
    );
    expect(container.querySelector("h2")?.textContent).toBe("标题");
    expect(container.querySelectorAll("ul > li")).toHaveLength(2);
    expect(container.querySelector("strong")?.textContent).toBe("二");
    expect(container.querySelector("em")?.textContent).toBe("斜");
    expect(container.querySelector("del")?.textContent).toBe("删");
    expect(container.querySelector("pre code")?.textContent).toBe("const a = 1;");
    expect(container.querySelector("blockquote")?.textContent).toContain("引用");
    expect(container.querySelector("hr")).not.toBeNull();
    expect(screen.getByTestId("code-lang").textContent).toBe("ts");
    expect(container.textContent).not.toContain("##");
    expect(container.textContent).not.toContain("**");
  });

  it("排版节奏类值：段落 / 标题 / 列表 / 引用 / hr / 行内 code / 链接", () => {    const { container } = renderMarkdown(
      "# 一\n\n## 二\n\n### 三\n\n#### 四\n\n段落\n\n- 甲\n- 乙\n\n> 引用\n\n---\n\n`x` [外](https://x.dev) [内](docs/a.md#L3)",
    );
    const cls = (selector: string) => container.querySelector(selector)?.className ?? "";
    expect(cls("p")).toContain("my-4");
    expect(cls("h1")).toContain("mt-8");
    expect(cls("h1")).toContain("mb-4");
    expect(cls("h2")).toContain("mt-8");
    expect(cls("h3")).toContain("mt-8");
    expect(cls("h4")).toContain("my-4");
    expect(cls("ul")).toContain("my-4");
    expect(cls("ul")).toContain("pl-[18px]");
    expect(cls("ul")).toContain("[&>li+li]:mt-1.5");
    expect(cls("blockquote")).toContain("mt-4");
    expect(cls("blockquote")).toContain("pl-[14px]");
    expect(cls("blockquote")).toContain("border-l-2");
    expect(cls("hr")).toContain("my-8");
    expect(cls("hr")).toContain("h-[0.5px]");
    expect(cls("hr")).toContain("border-0");
    expect(cls("hr")).toContain("bg-line");
    const inlineCode = container.querySelector("code");
    expect(inlineCode?.className).toContain("border-[0.5px]");
    expect(inlineCode?.className).toContain("px-[5px]");
    expect(inlineCode?.className).toContain("rounded");
    const link = container.querySelector("a");
    expect(link?.className).toContain("no-underline");
    expect(link?.className).toContain("hover:underline");
    expect(link?.className).toContain("hover:decoration-dotted");
    expect(link?.className).toContain("hover:underline-offset-[3px]");
    expect(link?.className).toContain("focus-visible:underline");
    const internal = container.querySelector('[data-testid="internal-link"]');
    expect(internal?.className).toContain("no-underline");
    expect(internal?.className).toContain("hover:decoration-dotted");
  });

  it("表格渲染", () => {
    const { container } = renderMarkdown("| 列一 | 列二 |\n| --- | --- |\n| a | b |");
    expect(container.querySelectorAll("table th")).toHaveLength(2);
    expect(container.querySelectorAll("table td")).toHaveLength(2);
  });

  it("原始 HTML 只成文本，DOM 不新增 img/script", () => {
    const { container } = renderMarkdown(
      "前 <img src=x onerror=alert(1)> 后 <script>alert(1)</script>",
    );
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(container.textContent).toContain("<img src=x onerror=alert(1)>");
  });

  it("链接：外链新窗、内链回调、危险协议不成链", () => {
    renderMarkdown(
      "[外](https://x.dev) [内](docs/a.md#L3) [坏](javascript:alert(1))",
    );
    const external = screen.getByRole("link", { name: "外" });
    expect(external.getAttribute("target")).toBe("_blank");
    expect(external.getAttribute("rel")).toContain("noopener");
    expect(external.getAttribute("rel")).toContain("noreferrer");

    fireEvent.click(screen.getByTestId("internal-link"));
    expect(openFile).toHaveBeenCalledWith("docs/a.md", 3);

    expect(screen.queryByRole("link", { name: "坏" })).toBeNull();
    expect(screen.getByText(/\[坏\]\(javascript:alert\(1\)\)/)).toBeTruthy();
  });

  it("正文里出现的已修改文件名变成可点击链接，没改过的保持原文", () => {
    openFile.mockClear();
    const { container } = render(
      <MarkdownText
        text="改好了 loop/VERIFIERS.md，也动了 tasks.md 与 VERIFIERS.md。"
        onOpenFile={openFile}
        filePaths={["loop/VERIFIERS.md"]}
      />,
    );

    const links = screen.getAllByTestId("file-link");
    // 全路径与 basename 两种写法都认，都落到同一个已修改文件。
    expect(links.map((link) => link.getAttribute("data-path"))).toEqual([
      "loop/VERIFIERS.md",
      "loop/VERIFIERS.md",
    ]);
    // 没改过的文件名不成链。
    const linked = [...container.querySelectorAll('[data-testid="file-link"]')].map(
      (node) => node.textContent,
    );
    expect(linked).not.toContain("tasks.md");

    fireEvent.click(links[0]!);
    expect(openFile).toHaveBeenCalledWith("loop/VERIFIERS.md", null);
  });

  it("没有已修改文件时不把普通文本改成链接", () => {
    const { container } = render(<MarkdownText text="看看 README.md" onOpenFile={openFile} />);
    expect(container.querySelectorAll('[data-testid="file-link"]')).toHaveLength(0);
  });

  it("标题只给两级字号", () => {
    const { container } = renderMarkdown("# 一\n\n## 二\n\n### 三\n\n#### 四");
    const sizes = ["h1", "h2", "h3", "h4"].map((tag) => {
      const className = container.querySelector(tag)?.className ?? "";
      return /\btext-[a-z0-9]+\b/.exec(className)?.[0] ?? "";
    });
    expect(sizes[0]).toBeTruthy();
    expect(sizes[0]).toBe(sizes[1]);
    expect(sizes[2]).toBe(sizes[3]);
    expect(sizes[0]).not.toBe(sizes[2]);
  });

  it("流式追加：未闭合围栏与已完成块都不重挂载", () => {
    const first = "# 标题\n\n```ts\nconst a = 1;";
    const { container, rerender } = renderMarkdown(first);
    const heading = container.querySelector("h2, h1");
    const code = container.querySelector("pre");
    expect(code).not.toBeNull();

    rerender(<MarkdownText text={`${first}\nconst b = 2;`} onOpenFile={openFile} />);
    expect(container.querySelector("h1")).toBe(heading);
    expect(container.querySelector("pre")).toBe(code);

    rerender(
      <MarkdownText text={`${first}\nconst b = 2;\n\`\`\`\n\n追加段落`} onOpenFile={openFile} />,
    );
    expect(container.querySelector("h1")).toBe(heading);
    expect(container.querySelector("pre")).toBe(code);
    expect(container.textContent).toContain("追加段落");
  });
});
