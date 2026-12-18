// @vitest-environment jsdom
import { useRef } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { stampTime } from "../../src/core/time";
import SessionTimeline from "../../src/components/SessionTimeline";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import { useAppStore } from "../../src/stores/app";

function record(
  type: string,
  seq: number,
  payload: Record<string, unknown>,
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq, ts, payload };
}

const RECORDS: EventRecord[] = [
  record("turn/start", 0, { turn_id: "t1" }),
  record("user/message", 1, { content: "帮我读一下笔记" }),
  record("model/response", 2, { step_id: "s1", blocks: [{ type: "text", text: "读完了" }] }),
  record("turn/end", 3, { steps: 1, stop_reason: "MODEL_COMPLETED" }),
  record("turn/start", 4, { turn_id: "t2" }),
  record("user/message", 5, { content: "再写一份摘要" }),
];

/** 真画布只提供滚动容器与消息行；这里用同一套 data-testid 复刻两条消息。 */
function Harness() {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div>
      <div ref={ref} data-testid="fake-scroll">
        <div className="canvas-inner">
          <div data-testid="message-row" data-role="user" data-seq="1">
            帮我读一下笔记
          </div>
          <div data-testid="message-row" data-role="assistant" data-seq="2">
            读完了
          </div>
          <div data-testid="message-row" data-role="user" data-seq="5">
            再写一份摘要
          </div>
        </div>
      </div>
      <SessionTimeline scrollerRef={ref} />
    </div>
  );
}

function mount(records: EventRecord[] = RECORDS) {
  useAppStore.setState({
    settings: structuredClone(DEFAULT_SETTINGS),
    currentSessionId: "s-test",
    projection: { lastSeq: records.at(-1)?.seq ?? -1, records, foldedTurns: 0 },
  });
  render(<Harness />);
}

beforeEach(() => {
  useAppStore.setState({ currentSessionId: null, projection: { lastSeq: -1, records: [], foldedTurns: 0 } });
});

afterEach(() => {
  cleanup();
});

describe("SessionTimeline", () => {
  it("一条用户消息一个刻度，位置取内容的相对高度", () => {
    mount();
    const ticks = screen.getAllByTestId("timeline-tick");
    expect(ticks).toHaveLength(2);
    expect(ticks[0]).toHaveAttribute("data-seq", "1");
    expect(ticks[1]).toHaveAttribute("data-seq", "5");
    expect(ticks[0]).toHaveAttribute("data-selected", "false");
  });

  it("hover 才弹气泡：时间在顶部，用户摘要正常字重，回答摘要弱化", () => {
    mount();
    const tick = screen.getAllByTestId("timeline-tick")[0]!;
    expect(screen.queryByTestId("timeline-preview")).toBeNull();

    fireEvent.mouseEnter(tick);
    expect(screen.getByTestId("timeline-preview")).toBeInTheDocument();
    expect(screen.getByTestId("timeline-time")).toHaveTextContent(
      stampTime("2026-12-10T00:00:00Z"),
    );
    expect(screen.getByTestId("timeline-user")).toHaveTextContent("帮我读一下笔记");
    expect(screen.getByTestId("timeline-answer")).toHaveTextContent("读完了");

    fireEvent.mouseLeave(tick);
    expect(screen.queryByTestId("timeline-preview")).toBeNull();
  });

  it("该段还没有回答时气泡不显示回答摘要", () => {
    mount();
    fireEvent.mouseEnter(screen.getAllByTestId("timeline-tick")[1]!);
    expect(screen.getByTestId("timeline-user")).toHaveTextContent("再写一份摘要");
    expect(screen.queryByTestId("timeline-answer")).toBeNull();
  });

  it("点击刻度选中并定位；选中态不弹气泡，键盘聚焦也不弹", () => {
    mount();
    const tick = screen.getAllByTestId("timeline-tick")[0]!;
    fireEvent.click(tick);
    expect(tick).toHaveAttribute("data-selected", "true");
    expect(tick).toHaveAttribute("aria-current", "true");
    expect(screen.queryByTestId("timeline-preview")).toBeNull();

    tick.focus();
    expect(document.activeElement).toBe(tick);
    expect(screen.queryByTestId("timeline-preview")).toBeNull();

    fireEvent.click(screen.getAllByTestId("timeline-tick")[1]!);
    expect(screen.getAllByTestId("timeline-tick")[0]).toHaveAttribute("data-selected", "false");
    expect(screen.getAllByTestId("timeline-tick")[1]).toHaveAttribute("data-selected", "true");
  });

  it("没有消息时不画轨道", () => {
    mount([record("turn/start", 0, { turn_id: "t1" })]);
    expect(screen.queryByTestId("session-timeline")).toBeNull();
  });
});
