// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import ToolRow from "../../src/components/ToolRow";
import type { ToolCard } from "../../src/core/tools";
import { useAppStore } from "../../src/stores/app";

function card(overrides: Partial<ToolCard> = {}): ToolCard {
  return {
    callId: "c1",
    name: "bash",
    intent: "terminal",
    status: "ok",
    summary: "命令已执行",
    detail: "ls",
    stat: null,
    args: { command: "ls" },
    resultText: "a.ts",
    outcome: "OK",
    approval: null,
    cancelled: false,
    stepId: "s1",
    callSeq: 1,
    resultSeq: 2,
    ...overrides,
  };
}

describe("ToolRow", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({
      selectedToolCallId: null,
      diffSelection: null,
      rightRailOpen: false,
      rightRailTab: "file",
    });
  });

  it("运行中标题只说具体动作：工具名 · 参数首行", () => {
    render(<ToolRow card={card({ status: "running", resultText: null })} />);
    const title = screen.getByTestId("tool-row-title");
    expect(title.textContent).toBe("bash · ls");
    // 相位词与文字流光只在交互总标题上：步骤行不再重复。
    expect(title.className).not.toContain("status-shimmer");
    expect(title.querySelector(".status-shimmer")).toBeNull();
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-name", "bash");
    expect(screen.getByTestId("tool-row-icon").className).toContain("icon-sweep");
  });

  it("读写文件的运行中标题只写文件名", () => {
    render(
      <ToolRow
        card={card({
          name: "read",
          intent: "read",
          status: "running",
          resultText: null,
          detail: null,
          args: { path: "notes.txt" },
        })}
      />,
    );
    expect(screen.getByTestId("tool-row-title").textContent).toBe("notes.txt");
  });

  it("不是最新的执行行不带流光，箭头等图标也保持静止", () => {
    render(<ToolRow card={card({ status: "running", resultText: null })} live={false} />);
    const title = screen.getByTestId("tool-row-title");
    expect(title.textContent).toBe("bash · ls");
    expect(title.querySelector(".status-shimmer")).toBeNull();
    expect(screen.getByTestId("tool-row-icon").className).not.toContain("icon-sweep");
  });

  it("定稿标题是结束态标签 · 工具名，参数进展开体", () => {
    render(<ToolRow card={card()} />);
    const title = screen.getByTestId("tool-row-title");
    expect(title.textContent).toBe("已执行命令 · bash");
    expect(title.className).not.toContain("status-shimmer");
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-name", "bash");
    expect(screen.getByTestId("tool-row-icon").className).not.toContain("icon-sweep");
    expect(screen.getByTestId("tool-row")).not.toHaveTextContent("ls");

    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-expanded", "true");
    expect(screen.getByTestId("tool-row")).toHaveTextContent('"command": "ls"');
    expect(screen.getByTestId("tool-row")).toHaveTextContent("a.ts");
  });

  it("失败仍显示已执行命令 · bash，只换失败色", () => {
    render(<ToolRow card={card({ status: "failed", summary: "命令执行失败" })} />);
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-status", "failed");
    const title = screen.getByTestId("tool-row-title");
    expect(title.textContent).toBe("已执行命令 · bash");
    expect(title.className).toContain("text-red-300");
  });

  it("详情按钮只设置右栏选中项，不展开", () => {
    render(<ToolRow card={card({ status: "failed", summary: "命令执行失败" })} />);
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-status", "failed");
    fireEvent.click(screen.getByTestId("tool-details"));
    expect(useAppStore.getState().selectedToolCallId).toBe("c1");
    expect(screen.getByRole("button", { expanded: false })).toBeInTheDocument();
  });

  it("取消态有独立标记", () => {
    render(<ToolRow card={card({ status: "cancelled", cancelled: true })} />);
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-status", "cancelled");
  });

  it("查看变更只切右栏，不展开所在行", () => {
    const diff = {
      path: "a.txt",
      before: "one\n",
      after: "one\ntwo\n",
      rows: [{ type: "add" as const, text: "two", oldLine: null, newLine: 2 }],
      added: 1,
      removed: 0,
      truncated: false,
    };
    render(
      <ToolRow
        card={card({ name: "write", intent: "diff", summary: "文件已写入" })}
        diff={diff}
      />,
    );

    fireEvent.click(screen.getByTestId("tool-view-changes"));

    expect(useAppStore.getState().rightRailTab).toBe("changes");
    expect(useAppStore.getState().diffSelection).toBe("a.txt");
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-expanded", "false");
    expect(screen.getByRole("button", { expanded: false })).toBeInTheDocument();
  });
});
