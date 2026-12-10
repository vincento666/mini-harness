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
    useAppStore.setState({ selectedToolCallId: null });
  });

  it("折叠显示摘要，展开显示参数与结果", () => {
    render(<ToolRow card={card()} seq={1} />);
    expect(screen.getByTestId("tool-row")).toHaveTextContent("命令已执行");
    expect(screen.getByTestId("tool-row")).not.toHaveTextContent("a.ts");

    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(screen.getByTestId("tool-row")).toHaveTextContent("a.ts");
  });

  it("详情按钮只设置右栏选中项，不展开", () => {
    render(<ToolRow card={card({ status: "failed", summary: "命令执行失败" })} seq={1} />);
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-status", "failed");
    fireEvent.click(screen.getByTestId("tool-details"));
    expect(useAppStore.getState().selectedToolCallId).toBe("c1");
    expect(screen.getByRole("button", { expanded: false })).toBeInTheDocument();
  });

  it("取消态有独立标记", () => {
    render(<ToolRow card={card({ status: "cancelled", cancelled: true })} seq={1} />);
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-status", "cancelled");
  });
});
