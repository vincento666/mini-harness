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

  it("折叠显示摘要，展开显示参数与结果", () => {
    render(<ToolRow card={card()} />);
    expect(screen.getByTestId("tool-row")).toHaveTextContent("命令已执行");
    expect(screen.getByTestId("tool-row")).not.toHaveTextContent("a.ts");

    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-expanded", "true");
    expect(screen.getByTestId("tool-row")).toHaveTextContent("a.ts");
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
