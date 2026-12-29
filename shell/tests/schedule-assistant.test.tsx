// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ScheduleChatList from "../src/components/schedule/ScheduleChatList";
import ScheduleMain from "../src/components/schedule/ScheduleMain";

afterEach(cleanup);

describe("schedule assistant S9a shell", () => {
  it("对话列表渲染用户/助手气泡、✓ 已同步日程、动作按钮与末尾建议", () => {
    const onAction = vi.fn();
    const onSuggestion = vi.fn();
    render(<ScheduleChatList messages={[{ role: "user", text: "把复盘改到周六" }, { role: "assistant", text: "已改到周六 10:00。", ok: true, actions: [{ type: "undo", label: "撤销上一步" }] }]} suggestions={["看看今天"]} onAction={onAction} onSuggestion={onSuggestion} />);
    expect(screen.getByTestId("schedule-msg-user")).toHaveTextContent("把复盘改到周六");
    expect(screen.getByTestId("schedule-msg-assistant")).toHaveTextContent("已改到周六 10:00。");
    expect(screen.getByTestId("schedule-msg-synced")).toHaveTextContent("✓ 已同步日程");
    fireEvent.click(screen.getByTestId("schedule-msg-action-undo"));
    expect(onAction).toHaveBeenCalledWith({ type: "undo", label: "撤销上一步" });
    expect(screen.getByTestId("schedule-chat-list").lastElementChild).toBe(screen.getByTestId("schedule-suggestions"));
    fireEvent.click(screen.getByTestId("schedule-suggestion"));
    expect(onSuggestion).toHaveBeenCalledWith("看看今天");
  });

  it("空态保留欢迎语与建议 chip，输入栏工具栏齐全且不接真实发送", () => {
    render(<ScheduleMain />);
    expect(screen.getByTestId("schedule-msg-assistant")).toHaveTextContent("告诉我安排就行，改完右侧日程窗口同步更新。");
    expect(screen.getAllByTestId("schedule-suggestion")).toHaveLength(3);
    expect(screen.getByTestId("schedule-context-add")).toBeInTheDocument();
    expect(screen.getByTestId("schedule-context-chip")).toHaveTextContent("个人日程上下文");
    expect(screen.getByTestId("schedule-model-chip")).toHaveTextContent("deepseek-v4.1-flash");
    const send = screen.getByTestId("schedule-send");
    expect(send).toBeDisabled();
    fireEvent.click(screen.getAllByTestId("schedule-suggestion")[0]!);
    expect(screen.getByTestId("schedule-composer")).toHaveValue("看看我今天有什么安排");
    expect(send).toBeEnabled();
    fireEvent.submit(screen.getByTestId("schedule-composer").closest("form")!);
    expect(screen.getAllByTestId("schedule-msg-assistant")).toHaveLength(1);
    expect(screen.queryByTestId("schedule-msg-user")).toBeNull();
  });
});
