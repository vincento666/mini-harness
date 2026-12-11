// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import SessionSidebar from "../../src/components/SessionSidebar";
import { useAppStore } from "../../src/stores/app";
import type { SessionEntry } from "../../src/runtime/types";

function entry(overrides: Partial<SessionEntry> = {}): SessionEntry {
  return {
    session_id: overrides.session_id ?? "a".repeat(32),
    title: overrides.title ?? "一个会话",
    status: overrides.status ?? "idle",
    workspace: overrides.workspace ?? "/w",
    created_at: overrides.created_at ?? new Date().toISOString(),
    last_seq: 0,
    turns: overrides.turns ?? 0,
    parent_session_id: null,
    depth: 0,
  };
}

afterEach(() => {
  cleanup();
  useAppStore.setState({
    sessions: [],
    sessionsLoaded: false,
    sessionsError: null,
    currentSessionId: null,
  });
});

describe("SessionSidebar 列表信息", () => {
  it("显示 turns 徽标与相对时间，turns=0 时省略徽标", () => {
    const withTurns = entry({ session_id: "b".repeat(32), turns: 3, title: "多轮任务" });
    const fresh = entry({ session_id: "c".repeat(32), turns: 0, title: "新会话" });
    useAppStore.setState({ sessions: [withTurns, fresh], sessionsLoaded: true });

    render(<SessionSidebar />);

    expect(screen.getByTestId(`session-turns-${withTurns.session_id}`)).toHaveTextContent("3 轮");
    expect(screen.queryByTestId(`session-turns-${fresh.session_id}`)).toBeNull();
    expect(screen.getByTestId(`session-time-${withTurns.session_id}`)).toHaveTextContent("刚刚");
    expect(screen.getByTestId(`session-item-${withTurns.session_id}`)).toHaveAttribute(
      "title",
      "多轮任务",
    );
  });

  it("首次加载显示加载文案，加载完为空才显示暂无会话", () => {
    useAppStore.setState({ sessions: [], sessionsLoaded: false });
    const { unmount } = render(<SessionSidebar />);
    expect(screen.getByTestId("sessions-loading")).toHaveTextContent("正在加载会话…");
    unmount();

    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);
    expect(screen.queryByTestId("sessions-loading")).toBeNull();
    expect(screen.getByText("暂无会话")).toBeInTheDocument();
  });
});
