// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import CodeBlock from "../../src/components/CodeBlock";

const writeText = vi.fn(() => Promise.resolve());

beforeEach(() => {
  writeText.mockClear();
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText },
  });
});

afterEach(cleanup);

function lines(count: number): string {
  return Array.from({ length: count }, (_, index) => `line ${index + 1}`).join("\n");
}

describe("CodeBlock", () => {
  it("语言标签、缺省 text、等宽与横向滚动", () => {
    render(<CodeBlock lang="ts" text="const a = 1;" />);
    expect(screen.getByTestId("code-lang").textContent).toBe("ts");
    const body = screen.getByTestId("code-body");
    expect(body.className).toContain("overflow-x-auto");
    expect(body.className).toContain("font-mono");
    cleanup();
    render(<CodeBlock lang={null} text="plain" />);
    expect(screen.getByTestId("code-lang").textContent).toBe("text");
  });

  it("显示时裁掉尾随换行，复制取全文", () => {
    render(<CodeBlock lang="ts" text={"a\nb\n"} />);
    expect(screen.getByTestId("code-body").textContent).toBe("a\nb");
    fireEvent.click(screen.getByTestId("code-copy"));
    expect(writeText).toHaveBeenCalledWith("a\nb");
  });

  it("复制回显对勾并在动画结束后复位", async () => {
    render(<CodeBlock lang="ts" text="x" />);
    const button = screen.getByTestId("code-copy");
    expect(button.getAttribute("aria-label")).toBe("复制代码");
    fireEvent.click(button);
    await screen.findByTestId("copy-feedback");
    expect(button.getAttribute("aria-label")).toBe("已复制");
    expect(button.getAttribute("title")).toBe("已复制");
    fireEvent.animationEnd(screen.getByTestId("copy-feedback"));
    expect(button.getAttribute("aria-label")).toBe("复制代码");
  });

  it("超过 400 行折叠，展开不改滚动位置", () => {
    render(<CodeBlock lang="ts" text={lines(500)} />);
    const body = screen.getByTestId("code-body");
    expect(body.textContent?.split("\n")).toHaveLength(400);
    body.scrollTop = 120;
    fireEvent.click(screen.getByRole("button", { name: "显示全部（共 500 行）" }));
    expect(screen.getByTestId("code-body").textContent?.split("\n")).toHaveLength(500);
    expect(screen.getByTestId("code-body").scrollTop).toBe(120);
    expect(screen.queryByRole("button", { name: "显示全部（共 500 行）" })).toBeNull();
  });

  it("400 行以内不出现折叠按钮", () => {
    render(<CodeBlock lang={null} text={lines(400)} />);
    expect(screen.queryByTestId("code-expand")).toBeNull();
  });
});
