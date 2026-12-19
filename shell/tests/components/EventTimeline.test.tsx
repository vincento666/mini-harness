// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import EventTimeline from "../../src/components/EventTimeline";

function record(seq: number, type: string, payload: Record<string, unknown>): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-1",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

const records = [
  record(0, "session/start", { provider: "mock" }),
  record(1, "user/message", { content: "你好" }),
  record(2, "mystery/what", { detail: "未注册的类型也要显示" }),
];

describe("EventTimeline", () => {
  afterEach(cleanup);

  it("按 seq 列出全部 durable 类型，未知类型也可展开 JSON", () => {
    render(<EventTimeline records={records} focusSeq={null} />);

    const rows = screen.getAllByTestId("event-row");
    expect(rows.map((row) => row.getAttribute("data-seq"))).toEqual(["0", "1", "2"]);
    expect(rows[2]).toHaveAttribute("data-type", "mystery/what");
    // 折叠态只留「#seq 类型」：payload 是展开后才看的内容，不做预览。
    expect(rows[2]).not.toHaveTextContent("未注册的类型也要显示");

    fireEvent.click(rows[2].querySelector('[data-testid="event-toggle"]') as HTMLElement);
    expect(rows[2]).toHaveAttribute("data-expanded", "true");
    expect(rows[2].querySelector('[data-testid="event-json"]')).toHaveTextContent(
      "未注册的类型也要显示",
    );
  });

  it("按类型筛选后只显示该类型", () => {
    render(<EventTimeline records={records} focusSeq={null} />);

    fireEvent.change(screen.getByTestId("event-filter"), { target: { value: "user/message" } });

    const rows = screen.getAllByTestId("event-row");
    expect(rows).toHaveLength(1);
    expect(rows[0]).toHaveAttribute("data-type", "user/message");
  });

  it("focusSeq 使对应行展开", () => {
    render(<EventTimeline records={records} focusSeq={2} />);

    const row = screen
      .getAllByTestId("event-row")
      .find((item) => item.getAttribute("data-seq") === "2");
    expect(row).toHaveAttribute("data-expanded", "true");
    expect(row?.querySelector('[data-testid="event-json"]')).toBeInTheDocument();
  });

  it("折叠态只留序号与类型，payload 与箭头都按展开态切换", () => {
    render(<EventTimeline records={records} focusSeq={null} />);

    const rows = screen.getAllByTestId("event-row");
    expect(rows[2]).not.toHaveTextContent("未注册的类型也要显示");
    expect(rows[2]?.querySelector('[data-testid="event-json"]')).toBeNull();
    for (const row of rows) {
      const chevron = row.querySelector('[data-testid="event-chevron"]');
      expect(chevron).not.toBeNull();
      expect(chevron?.getAttribute("class")).not.toContain("is-open");
    }
    fireEvent.click(rows[0]?.querySelector('[data-testid="event-toggle"]') as HTMLElement);
    expect(
      rows[0]?.querySelector('[data-testid="event-chevron"]')?.getAttribute("class"),
    ).toContain("is-open");
  });
});
