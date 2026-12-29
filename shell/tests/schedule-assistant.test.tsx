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

  it("空态保留欢迎语与建议 chip；发送本地回显并带同步标记与动作", () => {
    render(<ScheduleMain />);
    expect(screen.getByTestId("schedule-msg-assistant")).toHaveTextContent("告诉我安排就行，改完右侧日程窗口同步更新。");
    expect(screen.getAllByTestId("schedule-suggestion")).toHaveLength(3);
    const send = screen.getByTestId("schedule-send");
    expect(send).toBeDisabled();
    fireEvent.click(screen.getAllByTestId("schedule-suggestion")[0]!);
    expect(screen.getByTestId("schedule-composer")).toHaveValue("看看我今天有什么安排");
    expect(send).toBeEnabled();
    fireEvent.submit(screen.getByTestId("schedule-composer").closest("form")!);
    expect(screen.getByTestId("schedule-msg-user")).toHaveTextContent("看看我今天有什么安排");
    expect(screen.getAllByTestId("schedule-msg-assistant")).toHaveLength(2);
    expect(screen.getByTestId("schedule-msg-synced")).toHaveTextContent("✓ 已同步日程");
    expect(screen.getByTestId("schedule-msg-action-undo")).toHaveTextContent("撤销上一步");
    expect(screen.getByTestId("schedule-composer")).toHaveValue("");
    fireEvent.click(screen.getByTestId("schedule-msg-action-undo"));
    expect(screen.queryByTestId("schedule-msg-user")).toBeNull();
    expect(screen.getByTestId("schedule-composer-notice")).toHaveTextContent("已撤销上一步（本地演示）");
  });

  it("+ 打开带入上下文菜单并反馈，模型 chip 可点击切换", () => {
    render(<ScheduleMain />);
    const add = screen.getByTestId("schedule-context-add");
    expect(add).toHaveAttribute("aria-haspopup", "menu");
    expect(add).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(add);
    expect(add).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByTestId("schedule-context-menu")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("schedule-context-option-待确认日程"));
    expect(screen.getByTestId("schedule-context-chip")).toHaveTextContent("待确认日程");
    expect(screen.getByTestId("schedule-composer-notice")).toHaveTextContent("待确认日程");
    const modelChip = screen.getByTestId("schedule-model-chip");
    expect(modelChip).toHaveAttribute("aria-haspopup", "menu");
    fireEvent.click(modelChip);
    expect(screen.getByTestId("schedule-model-menu")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("schedule-model-option-deepseek-v4.1"));
    expect(screen.getByTestId("schedule-model-chip")).toHaveTextContent("deepseek-v4.1");
    expect(screen.getByTestId("schedule-composer-notice")).toHaveTextContent("已选择模型");
  });
});
