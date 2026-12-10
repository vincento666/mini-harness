// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import UsageBar from "../../src/components/UsageBar";

function record(type: string, seq: number, payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq, ts: "2026-12-10T00:00:00Z", payload };
}

function usage(seq: number, buckets: Record<string, number>): EventRecord {
  return record("model/response", seq, { step_id: `s${seq}`, usage: buckets });
}

describe("UsageBar", () => {
  afterEach(cleanup);

  it("无 usage 时显示 —，不渲染占用条", () => {
    render(<UsageBar records={[record("model/request", 1, { step_id: "s1" })]} />);
    expect(screen.getByTestId("usage-empty")).toHaveTextContent("—");
    expect(screen.queryByTestId("usage-occupancy")).toBeNull();
  });

  it("四桶分列并附 reasoning 子集提示，展开显示逐 step", async () => {
    render(
      <UsageBar
        records={[
          usage(1, { input_tokens: 10, cache_read_tokens: 20, cache_write_tokens: 3, output_tokens: 5, reasoning_tokens: 2 }),
          usage(2, { input_tokens: 1, output_tokens: 2 }),
        ]}
      />,
    );
    expect(screen.getByTestId("usage-input")).toHaveTextContent("11");
    expect(screen.getByTestId("usage-cache-read")).toHaveTextContent("20");
    expect(screen.getByTestId("usage-cache-write")).toHaveTextContent("3");
    expect(screen.getByTestId("usage-output")).toHaveTextContent("7");
    expect(screen.getByTestId("usage-reasoning")).toHaveTextContent("2");
    await userEvent.click(screen.getByTestId("usage-toggle"));
    expect(screen.getByTestId("usage-steps")).toHaveTextContent("s1");
  });

  it("窗口阈值：80 正常、81 琥珀、96 红并提示超窗风险；reserve 线在 reserve/window", () => {
    const records = (used: number) => [
      record("session/start", 0, { window: 1000, reserve: 100 }),
      usage(1, { input_tokens: used }),
    ];
    const { rerender } = render(<UsageBar records={records(800)} />);
    expect(screen.getByTestId("usage-occupancy")).toHaveAttribute("data-level", "normal");
    rerender(<UsageBar records={records(810)} />);
    expect(screen.getByTestId("usage-occupancy")).toHaveAttribute("data-level", "amber");
    rerender(<UsageBar records={records(960)} />);
    expect(screen.getByTestId("usage-occupancy")).toHaveAttribute("data-level", "red");
    expect(screen.getByTestId("occupancy-risk")).toHaveTextContent("超窗风险");
    expect(screen.getByTestId("reserve-line").style.left).toBe("10%");
  });
});
