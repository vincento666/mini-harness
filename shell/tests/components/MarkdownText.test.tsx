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

  it("标题只给两级字号", () => {
    const { container } = renderMarkdown("# 一\n\n## 二\n\n### 三\n\n#### 四");
    const sizes = ["h1", "h2", "h3", "h4"].map(
      (tag) => container.querySelector(tag)?.className ?? "",
    );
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
