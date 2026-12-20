// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Composer from "../../src/components/Composer";
import SessionCanvas from "../../src/components/SessionCanvas";
import SessionTopBar from "../../src/components/SessionTopBar";
import type { EventRecord } from "../../src/core/events";
import { useAppStore } from "../../src/stores/app";

function record(type: string, seq: number, payload: Record<string, unknown> = {}): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq, ts: "2026-12-10T00:00:00Z", payload };
}

function seed(): EventRecord[] {
  return [
    record("session/start", 0, { window: 1000, reserve: 100 }),
    record("turn/start", 1),
    record("user/message", 2, { blocks: [{ type: "text", text: "第一句" }] }),
    record("model/request", 3, { step_id: "s1" }),
    record("assistant/chunk", 4, { step_id: "s1", delta: { text: "流" } }),
    record("model/response", 5, { step_id: "s1", blocks: [{ type: "text", text: "答" }], usage: { input_tokens: 1, output_tokens: 1 } }),
  ];
}

function reset(records: EventRecord[]): void {
  useAppStore.setState({
    currentSessionId: "s",
    sessions: [
      {
        session_id: "s",
        title: "t",
        status: "running",
        workspace: "/w",
        created_at: "2026-12-10T00:00:00Z",
        last_seq: 5,
        turns: 1,
        parent_session_id: null,
        depth: 0,
      },
    ],
    projection: { lastSeq: 5, records, foldedTurns: 0 },
    baseline: null,
    replay: { active: false, cursor: null, speed: 1 },
    pending: [],
    composerError: null,
    commandResults: [],
  });
}

describe("回放", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    cleanup();
    useAppStore.getState().stopReplay();
    vi.useRealTimers();
  });

  it("按非 chunk 节拍推进、切速度、停止后清掉定时器", () => {
    reset(seed());
    render(<SessionCanvas />);
    act(() => {
      useAppStore.getState().setCanvasTab("trajectory");
    });
    fireEvent.click(screen.getByTestId("replay-start"));
    expect(useAppStore.getState().replay).toMatchObject({ active: true, cursor: -1, speed: 1 });

    act(() => {
      vi.advanceTimersByTime(120);
    });
    expect(useAppStore.getState().replay.cursor).toBe(0);

    fireEvent.click(screen.getByTestId("replay-speed-2"));
    expect(useAppStore.getState().replay.speed).toBe(2);
    act(() => {
      vi.advanceTimersByTime(60);
    });
    expect(useAppStore.getState().replay.cursor).toBe(1);

    fireEvent.click(screen.getByTestId("replay-stop"));
    expect(useAppStore.getState().replay.active).toBe(false);
    expect(useAppStore.getState().replay.cursor).toBeNull();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("切换会话与卸载都停止回放，不留下待触发 tick", () => {
    reset(seed());
    const { unmount } = render(<SessionCanvas />);
    act(() => {
      useAppStore.getState().setCanvasTab("trajectory");
    });
    fireEvent.click(screen.getByTestId("replay-start"));
    expect(vi.getTimerCount()).toBe(1);

    act(() => {
      useAppStore.getState().selectSession(null);
    });
    expect(useAppStore.getState().replay.active).toBe(false);
    expect(vi.getTimerCount()).toBe(0);

    useAppStore.setState({
      currentSessionId: "s",
      projection: { lastSeq: 5, records: seed(), foldedTurns: 0 },
    });
    act(() => {
      useAppStore.getState().setCanvasTab("trajectory");
    });
    fireEvent.click(screen.getByTestId("replay-start"));
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(useAppStore.getState().replay.active).toBe(false);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("回放期间到达的 live 帧在停止后不丢失", () => {
    const records = seed();
    reset(records);
    render(<SessionCanvas />);
    act(() => {
      useAppStore.getState().setCanvasTab("trajectory");
    });
    fireEvent.click(screen.getByTestId("replay-start"));

    act(() => {
      useAppStore.getState().applyFrame({
        kind: "durable",
        type: "turn/end",
        seq: 6,
        record: record("turn/end", 6, { steps: 1, tool_calls: 0 }),
      });
    });
    fireEvent.click(screen.getByTestId("replay-stop"));
    expect(useAppStore.getState().projection.records.map((item) => item.seq)).toContain(6);
  });

  it("回放中计量只统计游标前缀", () => {
    reset(seed());
    act(() => {
      useAppStore.setState({ replay: { active: true, cursor: 4, speed: 1 } });
    });
    render(<Composer />);
    expect(screen.getByTestId("usage-empty")).toBeInTheDocument();

    act(() => {
      useAppStore.setState({ replay: { active: true, cursor: 5, speed: 1 } });
    });
    fireEvent.click(screen.getByTestId("usage-toggle"));
    expect(screen.getByTestId("usage-input")).toHaveTextContent("1");
    expect(screen.getByTestId("usage-output")).toHaveTextContent("1");
  });

  it("回放中会话头仍按 live 投影显示待决", () => {
    const records = [
      ...seed(),
      record("approval/request", 6, { tool_call_id: "c1", name: "write", args: {} }),
    ];
    reset(records);
    render(
      <>
        <SessionTopBar />
        <SessionCanvas />
      </>,
    );
    act(() => {
      useAppStore.getState().setCanvasTab("trajectory");
    });
    act(() => {
      useAppStore.setState({ replay: { active: true, cursor: 4, speed: 1 } });
    });
    expect(screen.getByTestId("session-header-status")).toHaveAttribute("data-tone", "pending");
  });

  it("回放中 composer 禁用并说明原因", () => {    reset(seed());
    useAppStore.setState({ replay: { active: true, cursor: 2, speed: 2 } });
    render(<Composer />);
    expect(screen.getByTestId("composer-input")).toBeDisabled();
    expect(screen.getByTestId("composer-input")).toHaveAttribute("placeholder", "回放中");
    expect(screen.getByTestId("replay-composer-note")).toHaveTextContent("回放中");
  });
});
