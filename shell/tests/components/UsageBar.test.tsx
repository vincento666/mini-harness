// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import UsageBar from "../../src/components/UsageBar";

function record(
  type: string,
  seq: number,
  payload: Record<string, unknown>,
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq, ts, payload };
}

function usage(seq: number, buckets: Record<string, number>): EventRecord {
  return record("model/response", seq, { step_id: `s${seq}`, usage: buckets });
}

function bar(records: EventRecord[], foldedTurns = 0) {
  return <UsageBar records={records} sessionId="sess-1" foldedTurns={foldedTurns} />;
}

describe("UsageBar", () => {
  afterEach(cleanup);

  it("无 usage 时显示 —，不渲染 toggle、占用条与折叠注记", () => {
    render(bar([record("model/request", 1, { step_id: "s1" })], 3));
    expect(screen.getByTestId("usage-empty")).toHaveTextContent("—");
    expect(screen.queryByTestId("usage-toggle")).toBeNull();
    expect(screen.queryByTestId("usage-occupancy")).toBeNull();
    expect(screen.queryByTestId("usage-occupancy-percent")).toBeNull();
    expect(screen.queryByTestId("usage-folded")).toBeNull();
  });

  it("没有 usage 但请求已发出时，组合里 TPOT 与 TTFT 各显示 …（流式态可达）", () => {
    render(bar([record("model/request", 1, { step_id: "s1" })]));
    // 统计总量还没有，但「等首块」是当下事实：TPOT/TTFT 组合照常出现。
    expect(screen.getByTestId("usage-empty")).toHaveTextContent("—");
    expect(screen.getByTestId("usage-tpot")).toHaveTextContent("TPOT …");
    expect(screen.getByTestId("usage-tpot")).toHaveAttribute("data-state", "running");
    expect(screen.getByTestId("usage-ttft")).toHaveTextContent("TTFT …");
    expect(screen.getByTestId("usage-ttft")).toHaveAttribute("data-state", "running");
    expect(screen.getByTestId("usage-group-metrics").querySelectorAll("svg")).toHaveLength(1);
  });

  it("统计行显示轮/步/合计/缓存命中率，四桶在账单内", async () => {
    render(
      bar([
        record("turn/start", 0, { turn_id: "t1" }),
        usage(1, { input_tokens: 10, cache_read_tokens: 20, cache_write_tokens: 3, output_tokens: 5, reasoning_tokens: 2 }),
        record("turn/start", 2, { turn_id: "t2" }),
        usage(3, { input_tokens: 1, output_tokens: 2 }),
      ]),
    );
    expect(screen.getByTestId("usage-turns")).toHaveTextContent("2 轮");
    expect(screen.getByTestId("usage-steps")).toHaveTextContent("2 步");
    expect(screen.getByTestId("usage-total")).toHaveTextContent("41 tok");
    expect(screen.getByTestId("usage-cache-hit")).toHaveTextContent("缓存 58.8%");
    expect(screen.queryByTestId("usage-input")).toBeNull();
    expect(screen.queryByTestId("usage-cache-read")).toBeNull();
    expect(screen.queryByTestId("usage-output")).toBeNull();
    expect(screen.queryByTestId("usage-reasoning")).toBeNull();
    expect(screen.queryByTestId("usage-occupancy")).toBeNull();

    await userEvent.click(screen.getByTestId("usage-toggle"));
    expect(screen.getByTestId("usage-bill")).toBeInTheDocument();
    expect(screen.getByTestId("usage-input")).toHaveTextContent("11");
    expect(screen.getByTestId("usage-cache-read")).toHaveTextContent("20");
    expect(screen.getByTestId("usage-cache-write")).toHaveTextContent("3");
    expect(screen.getByTestId("usage-output")).toHaveTextContent("7");
    expect(screen.getByTestId("usage-reasoning")).toHaveTextContent("2");
    expect(screen.getAllByTestId("usage-bill-step")[0]).toHaveTextContent("s1");
  });

  it("窗口阈值：80 正常、81 琥珀、96 红并提示超窗风险；reserve 线在 reserve/window", async () => {
    const records = (used: number) => [
      record("session/start", 0, { window: 1000, reserve: 100 }),
      usage(1, { input_tokens: used }),
    ];
    const { rerender } = render(bar(records(800)));
    expect(screen.getByTestId("usage-occupancy-percent")).toHaveAttribute("data-level", "normal");
    rerender(bar(records(810)));
    expect(screen.getByTestId("usage-occupancy-percent")).toHaveAttribute("data-level", "amber");
    rerender(bar(records(960)));
    expect(screen.getByTestId("usage-occupancy-percent")).toHaveAttribute("data-level", "red");
    expect(screen.getByTestId("occupancy-risk")).toHaveTextContent("超窗风险");
    expect(screen.getByTestId("usage-occupancy-percent")).toHaveTextContent("96%");

    await userEvent.click(screen.getByTestId("usage-toggle"));
    expect(screen.getByTestId("usage-occupancy")).toHaveAttribute("data-level", "red");
    expect(screen.getByTestId("reserve-line").style.left).toBe("10%");
  });

  it("占用条与百分比的 title 同时给出已用、window、reserve", async () => {
    render(
      bar([
        record("session/start", 0, { window: 128000, reserve: 8192 }),
        usage(1, { input_tokens: 9600 }),
      ]),
    );
    const title = "已用 9600 / window 128000 / reserve 8192 token";
    expect(screen.getByTestId("usage-occupancy-percent")).toHaveAttribute("title", title);
    await userEvent.click(screen.getByTestId("usage-toggle"));
    expect(screen.getByTestId("usage-occupancy")).toHaveAttribute("title", title);
  });

  it("有 usage 但无 window 时统计行无占用段，账单内也无占用条", async () => {
    render(bar([usage(1, { input_tokens: 10 })]));
    expect(screen.queryByTestId("usage-occupancy-percent")).toBeNull();
    await userEvent.click(screen.getByTestId("usage-toggle"));
    expect(screen.getByTestId("usage-bill")).toBeInTheDocument();
    expect(screen.queryByTestId("usage-occupancy")).toBeNull();
    expect(screen.queryByTestId("reserve-line")).toBeNull();
  });

  it("流式中显示 …，定稿后显示会话总平均速率", () => {
    const streaming = [
      record("model/request", 1, { step_id: "s1" }),
      record("assistant/chunk", 2, { step_id: "s1", type: "text-delta", text: "a" }, "2026-12-10T00:00:01Z"),
    ];
    const { rerender } = render(bar(streaming));
    expect(screen.getByTestId("usage-tpot")).toHaveTextContent("TPOT …");
    expect(screen.getByTestId("usage-tpot")).toHaveAttribute("data-state", "running");
    rerender(
      bar([
        ...streaming,
        record("assistant/chunk", 3, { step_id: "s1", type: "text-delta", text: "b" }, "2026-12-10T00:00:03Z"),
        record(
          "model/response",
          4,
          { step_id: "s1", usage: { input_tokens: 1, output_tokens: 20 } },
          "2026-12-10T00:00:03Z",
        ),
      ]),
    );
    expect(screen.getByTestId("usage-tpot")).toHaveTextContent("TPOT 10 tok/s");
    expect(screen.getByTestId("usage-tpot")).toHaveAttribute("data-state", "settled");
  });

  it("底部口径是整段会话：两步 20/2s 与 10/4s 合起来是 5 tok/s，不是最近一步的 3 tok/s", () => {
    render(
      bar([
        record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
        record("assistant/chunk", 2, { step_id: "s1", type: "text-delta", text: "a" }, "2026-12-10T00:00:01Z"),
        record("assistant/chunk", 3, { step_id: "s1", type: "text-delta", text: "b" }, "2026-12-10T00:00:03Z"),
        record(
          "model/response",
          4,
          { step_id: "s1", usage: { input_tokens: 1, output_tokens: 20 } },
          "2026-12-10T00:00:03Z",
        ),
        record("model/request", 5, { step_id: "s2" }, "2026-12-10T00:00:03Z"),
        record("assistant/chunk", 6, { step_id: "s2", type: "text-delta", text: "c" }, "2026-12-10T00:00:04Z"),
        record("assistant/chunk", 7, { step_id: "s2", type: "text-delta", text: "d" }, "2026-12-10T00:00:08Z"),
        record(
          "model/response",
          8,
          { step_id: "s2", usage: { input_tokens: 1, output_tokens: 10 } },
          "2026-12-10T00:00:08Z",
        ),
      ]),
    );
    expect(screen.getByTestId("usage-tpot")).toHaveTextContent("TPOT 5 tok/s");
  });

  it("TPOT 与 TTFT 合成一组：只用一个左侧图标、同一行两项、中间一个「·」、无中文", () => {
    render(
      bar([
        record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00.000Z"),
        record(
          "assistant/chunk",
          2,
          { step_id: "s1", type: "text-delta", text: "a" },
          "2026-12-10T00:00:00.250Z",
        ),
        record(
          "assistant/chunk",
          3,
          { step_id: "s1", type: "text-delta", text: "b" },
          "2026-12-10T00:00:02.250Z",
        ),
        record(
          "model/response",
          4,
          { step_id: "s1", usage: { input_tokens: 1, output_tokens: 4 } },
          "2026-12-10T00:00:02.250Z",
        ),
      ]),
    );
    const group = screen.getByTestId("usage-group-metrics");
    expect(group.querySelectorAll("svg")).toHaveLength(1);
    expect(group).toContainElement(screen.getByTestId("usage-tpot"));
    expect(group).toContainElement(screen.getByTestId("usage-ttft"));
    expect(screen.getByTestId("usage-tpot")).toHaveTextContent("TPOT 2 tok/s");
    expect(screen.getByTestId("usage-ttft")).toHaveTextContent("TTFT 250 ms");
    // 图标在最左，两项按 TPOT → TTFT 顺序在同一行，中间只有一个与其余组相同的「·」。
    const sep = group.querySelectorAll(".sep");
    expect(sep).toHaveLength(1);
    expect(sep[0]).toHaveTextContent("·");
    expect(sep[0]).toHaveAttribute("aria-hidden", "true");
    expect(group.textContent).toBe("TPOT 2 tok/s·TTFT 250 ms");
    expect(group.textContent).not.toMatch(/[\u4e00-\u9fff]|均值|会话/);
  });

  it("TTFT 显示已完成回合的均值，和既有指标同一组的图标 + 文字", () => {
    render(
      bar([
        record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00.000Z"),
        record(
          "assistant/chunk",
          2,
          { step_id: "s1", type: "text-delta", text: "a" },
          "2026-12-10T00:00:00.250Z",
        ),
        record(
          "model/response",
          3,
          { step_id: "s1", usage: { input_tokens: 1, output_tokens: 4 } },
          "2026-12-10T00:00:01.000Z",
        ),
      ]),
    );
    expect(screen.getByTestId("usage-ttft")).toHaveTextContent("TTFT 250 ms");
    expect(screen.getByTestId("usage-ttft")).toHaveAttribute("data-state", "settled");
    // 与 TPOT 同组：共用左侧那一个图标。
    const group = screen.getByTestId("usage-group-metrics");
    expect(group.querySelectorAll("svg")).toHaveLength(1);
    expect(group).toContainElement(screen.getByTestId("usage-ttft"));
  });

  it("TTFT 只有请求、还没到首块时显示 …；没有步时不渲染该组", () => {
    const { rerender } = render(
      bar([
        record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00.000Z"),
        record(
          "model/response",
          2,
          { step_id: "s1", usage: { input_tokens: 1, output_tokens: 4 } },
          "2026-12-10T00:00:01.000Z",
        ),
        record("model/request", 3, { step_id: "s2" }, "2026-12-10T00:00:02.000Z"),
      ]),
    );
    expect(screen.getByTestId("usage-ttft")).toHaveTextContent("TTFT …");
    expect(screen.getByTestId("usage-ttft")).toHaveAttribute("data-state", "running");

    rerender(bar([usage(1, { input_tokens: 1, output_tokens: 2 })]));
    expect(screen.queryByTestId("usage-ttft")).toBeNull();
    expect(screen.queryByTestId("usage-group-metrics")).toBeNull();
  });

  it("定稿但无 usage 时不显示速率", () => {
    render(
      bar([
        record("model/request", 1, { step_id: "s1" }),
        record("assistant/chunk", 2, { step_id: "s1", type: "text-delta", text: "a" }),
        record("step/end", 3, { step_id: "s1", stop_reason: "cancelled" }),
      ]),
    );
    expect(screen.queryByTestId("usage-tpot")).toBeNull();
  });

  it("有 usage 且分页时显示窗口合计注记", () => {
    render(bar([usage(1, { input_tokens: 1, output_tokens: 2 })], 3));
    expect(screen.getByTestId("usage-folded")).toHaveTextContent("已折叠 3 轮");
  });
});
