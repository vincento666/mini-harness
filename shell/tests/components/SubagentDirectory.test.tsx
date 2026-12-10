// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import SubagentDirectory from "../../src/components/SubagentDirectory";
import { useAppStore } from "../../src/stores/app";

function session(
  sessionId: string,
  parent: string | null,
  status: "idle" | "running" | "ended" = "ended",
) {
  return {
    session_id: sessionId,
    title: sessionId,
    status,
    workspace: "/tmp",
    created_at: "2026-12-10T00:00:00Z",
    last_seq: 1,
    turns: 1,
    parent_session_id: parent,
    depth: parent === null ? 0 : 1,
  };
}

describe("SubagentDirectory", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({ sessions: [], currentSessionId: null });
  });

  it("只列当前父会话已登记的子会话", () => {
    useAppStore.setState({
      sessions: [
        session("p1", null, "idle"),
        session("child-1", "p1"),
        session("child-2", "other"),
      ],
      currentSessionId: "p1",
    });
    render(<SubagentDirectory />);

    expect(screen.getByTestId("subagent-directory-toggle")).toHaveTextContent("子代理（1）");
    fireEvent.click(screen.getByTestId("subagent-directory-toggle"));
    expect(screen.getAllByTestId("subagent-entry")).toHaveLength(1);
    expect(screen.getByTestId("subagent-entry")).toHaveTextContent("child-1");
  });

  it("没有已登记子会话时不出现入口", () => {
    useAppStore.setState({
      sessions: [session("p1", null, "running")],
      currentSessionId: "p1",
    });
    render(<SubagentDirectory />);
    expect(screen.queryByTestId("subagent-directory-toggle")).toBeNull();
  });

  it("点击子会话切到只读回放", () => {
    const selectSession = vi.fn();
    useAppStore.setState({
      sessions: [session("p1", null, "idle"), session("child-1", "p1")],
      currentSessionId: "p1",
      selectSession,
    });
    render(<SubagentDirectory />);
    fireEvent.click(screen.getByTestId("subagent-directory-toggle"));
    fireEvent.click(screen.getByTestId("subagent-entry"));
    expect(selectSession).toHaveBeenCalledWith("child-1");
  });
});
