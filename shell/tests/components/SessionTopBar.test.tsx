// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import SessionTopBar from "../../src/components/SessionTopBar";
import { useAppStore } from "../../src/stores/app";

function seed(extra: Record<string, unknown> = {}) {
  useAppStore.setState({
    currentSessionId: "s1",
    sessions: [{ session_id: "s1", title: "团队会话", status: "running", workspace: "/tmp/ws", created_at: "2026-12-29T00:00:00Z", last_seq: 0, turns: 0, parent_session_id: null, depth: 0, ...extra } as never],
    projection: { lastSeq: -1, records: [], foldedTurns: 0 } as never,
    canvasTab: "conversation",
    rightRailOpen: false,
  });
}

afterEach(cleanup);

describe("SessionTopBar v10.3 S4", () => {
  it("保留三页签，并渲染团队/成员 pill 占位、概览与右栏入口", () => {
    seed({ team: true, member_of: "lead" });
    render(<SessionTopBar />);
    expect(screen.getByTestId("canvas-current")).toHaveTextContent("团队会话");
    expect(screen.getByTestId("session-team-pill")).toHaveTextContent("智能体团队 · Lead");
    expect(screen.getByTestId("session-member-pill")).toHaveTextContent("成员会话");
    for (const id of ["view-conversation", "view-events", "view-trajectory", "session-brief-open", "right-rail-toggle"]) {
      expect(screen.getByTestId(id)).toBeInTheDocument();
    }
    fireEvent.click(screen.getByTestId("view-events"));
    expect(useAppStore.getState().canvasTab).toBe("events");
  });
});
