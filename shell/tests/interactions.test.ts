import { describe, expect, it } from "vitest";
import type { EventRecord } from "../src/core/events";
import type { CanvasEntry } from "../src/core/groups";
import {
  deriveInteractions,
  hasFinalSummary,
  segmentInteractions,
  type InteractionView,
} from "../src/core/interactions";

let counter = 0;

function record(
  type: string,
  payload: Record<string, unknown> = {},
  ts = "2026-12-17T00:00:00Z",
): EventRecord {
  counter += 1;
  return { schema_version: 2, type, session_id: "s", seq: counter, ts, payload };
}

function humanTurn(ts = "2026-12-17T00:00:00Z"): EventRecord[] {
  return [record("turn/start", {}, ts), record("user/message", { source: { kind: "user" } }, ts)];
}

function goalTurn(ts = "2026-12-17T00:00:00Z"): EventRecord[] {
  return [record("turn/start", {}, ts), record("user/message", { source: { kind: "goal", round: 1 } }, ts)];
}

function view(partial: Partial<InteractionView> = {}): InteractionView {
  return {
    index: 1,
    startSeq: 0,
    endSeq: 1,
    running: false,
    interrupted: false,
    stopReason: "MODEL_COMPLETED",
    ...partial,
  };
}

function messageEntry(role: "user" | "assistant", seq: number): CanvasEntry {
  return { kind: "row", row: { kind: "message", role, text: "正文", seq, interrupted: false } };
}

function turnEntry(turn: number, seq: number): CanvasEntry {
  return {
    kind: "group-footer",
    open: false,
    hasProcess: false,
    view: {
      kind: "turn-group",
      turn,
      seq,
      running: false,
      startedAt: "2026-12-17T00:00:00Z",
      endedAt: "2026-12-17T00:00:02Z",
      steps: 1,
      counts: {},
      files: [],
      liveCategory: null,
      stopReason: null,
    },
  };
}

describe("deriveInteractions 交互切分", () => {
  it("一次人类输入开一个交互：两个人类消息 → 两个交互", () => {
    counter = 0;
    const records = [
      ...humanTurn("2026-12-17T00:00:00Z"),
      record("step/start", {}),
      record("turn/end", { steps: 1, tool_calls: 0 }, "2026-12-17T00:00:02Z"),
      ...humanTurn("2026-12-17T00:01:00Z"),
      record("step/start", {}),
      record("turn/end", { steps: 1, tool_calls: 0 }, "2026-12-17T00:01:03Z"),
    ];
    const views = deriveInteractions(records);
    expect(views).toHaveLength(2);
    expect(views[0].index).toBe(1);
    expect(views[1].index).toBe(2);
  });

  it("goal 注入轮次并入同一交互，轮数累加", () => {
    counter = 0;
    const records = [
      ...humanTurn(),
      record("step/start", {}),
      record("turn/end", { steps: 1, tool_calls: 0 }, "2026-12-17T00:00:02Z"),
      ...goalTurn("2026-12-17T00:00:03Z"),
      record("step/start", {}),
      record("turn/end", { steps: 1, tool_calls: 0 }, "2026-12-17T00:00:05Z"),
    ];
    const views = deriveInteractions(records);
    expect(views).toHaveLength(1);
  });

  it("注入的 user/message 不算人类输入", () => {
    counter = 0;
    const records = [
      ...humanTurn(),
      record("turn/end", { steps: 1, tool_calls: 0 }),
      record("turn/start", {}),
      record("user/message", { source: "workspace-instructions" }),
      record("turn/end", { steps: 1, tool_calls: 0 }),
    ];
    expect(deriveInteractions(records)).toHaveLength(1);
  });
});

describe("deriveInteractions 收口", () => {
  it("未收尾的最后一轮让交互保持进行中，收尾后转结束", () => {
    counter = 0;
    const open = deriveInteractions([...humanTurn(), record("step/start", {})]);
    expect(open[0].running).toBe(true);
    const closed = deriveInteractions([
      ...humanTurn(),
      record("step/start", {}),
      record("turn/end", { steps: 1, tool_calls: 0 }),
    ]);
    expect(closed[0].running).toBe(false);
  });

  it("交互视图只保留分段与收口字段，不再维护第二套指标", () => {
    counter = 0;
    const [item] = deriveInteractions([...humanTurn()]);
    expect(Object.keys(item).sort()).toEqual([
      "endSeq",
      "index",
      "interrupted",
      "running",
      "startSeq",
      "stopReason",
    ]);
  });
});

describe("segmentInteractions 排序与归属", () => {
  it("人类消息在总标题外，执行内容在总标题内，最终总结正文留在外面", () => {
    const entries = [
      messageEntry("user", 1),
      turnEntry(1, 2),
      messageEntry("assistant", 3),
      turnEntry(2, 4),
      messageEntry("assistant", 5),
    ];
    const [segment] = segmentInteractions(entries, [view({ startSeq: 0, endSeq: 5 })]);
    expect(segment.view?.index).toBe(1);
    expect(segment.before.map((entry) => entry.kind)).toEqual(["row"]);
    expect(segment.body).toHaveLength(3);
    expect(segment.body.map((entry) => entry.kind)).toEqual([
      "group-footer",
      "row",
      "group-footer",
    ]);
    expect(segment.after).toHaveLength(1);
    expect(segment.after[0].kind === "row" && segment.after[0].row.kind === "message"
      ? segment.after[0].row.text
      : null).toBe("正文");
  });

  it("进行中不切最终总结：正文还在总标题里", () => {
    const entries = [messageEntry("user", 1), turnEntry(1, 2), messageEntry("assistant", 3)];
    const [segment] = segmentInteractions(entries, [
      view({ running: true, startSeq: 0, endSeq: 3 }),
    ]);
    expect(segment.after).toHaveLength(0);
    expect(segment.body).toHaveLength(2);
  });

  it("最后一个条目不是助手正文时不切出总结", () => {
    const entries = [messageEntry("user", 1), turnEntry(1, 2)];
    const [segment] = segmentInteractions(entries, [view({ startSeq: 0, endSeq: 2 })]);
    expect(segment.after).toHaveLength(0);
  });

  it("不同交互按 seq 区间各成一段，区间外条目单独成段", () => {
    const entries = [
      messageEntry("assistant", 1),
      messageEntry("user", 2),
      turnEntry(1, 3),
      messageEntry("assistant", 4),
    ];
    const views = [view({ index: 1, startSeq: 2, endSeq: 4 })];
    const segments = segmentInteractions(entries, views);
    expect(segments.map((segment) => segment.view?.index ?? null)).toEqual([null, 1]);
    expect(segments[0].before).toHaveLength(1);
    expect(segments[1].before).toHaveLength(1);
    expect(segments[1].after).toHaveLength(1);
  });

  it("异常收口不硬造总结：末段正文留在过程里，总结位置给状态行", () => {
    const entries = [
      messageEntry("user", 1),
      turnEntry(1, 2),
      messageEntry("assistant", 3),
    ];
    const [segment] = segmentInteractions(entries, [
      view({ startSeq: 0, endSeq: 3, stopReason: "MAX_STEPS" }),
    ]);
    expect(segment.after).toHaveLength(0);
    expect(segment.body).toHaveLength(2);
    expect(segment.status).toBe("没有最终总结：本轮以「已达步数上限」收口");
  });

  it("正常收口才有最终总结", () => {
    expect(hasFinalSummary(view({ stopReason: "MODEL_COMPLETED" }))).toBe(true);
    expect(hasFinalSummary(view({ stopReason: null }))).toBe(true);
    expect(hasFinalSummary(view({ stopReason: "ABORTED" }))).toBe(false);
    expect(hasFinalSummary(view({ running: true, stopReason: null }))).toBe(false);
  });

  it("交付物卡片跟到总结正文末尾，不在过程区里（UAT-B12b）", () => {
    const artifact: CanvasEntry = {
      kind: "row",
      row: { kind: "artifact", path: "out/report.md", title: "报告", seq: 4 },
    };
    const entries = [
      messageEntry("user", 1),
      turnEntry(1, 2),
      messageEntry("assistant", 3),
      artifact,
      messageEntry("assistant", 5),
    ];
    const [segment] = segmentInteractions(entries, [view({ startSeq: 0, endSeq: 5 })]);
    expect(segment.body.some((entry) => entry.kind === "row" && entry.row.kind === "artifact")).toBe(
      false,
    );
    const order = segment.after.map((entry) =>
      entry.kind === "row" ? entry.row.kind : entry.kind,
    );
    // 卡片排在最终总结之后，不插在过程正文里。
    expect(order).toEqual(["message", "artifact"]);
  });

  it("卡片排在末段正文之后时仍认得出最终总结", () => {
    const entries = [
      messageEntry("user", 1),
      turnEntry(1, 2),
      messageEntry("assistant", 3),
      { kind: "row", row: { kind: "artifact", path: "a.md", title: "a", seq: 4 } } as CanvasEntry,
    ];
    const [segment] = segmentInteractions(entries, [view({ startSeq: 0, endSeq: 4 })]);
    expect(segment.after.map((entry) => (entry.kind === "row" ? entry.row.kind : entry.kind))).toEqual(
      ["message", "artifact"],
    );
    expect(segment.body).toHaveLength(1);
  });
});

describe("deriveInteractions 中断", () => {
  it("上一个交互还在跑时来新用户消息：先收口并标中断", () => {
    counter = 0;
    const views = deriveInteractions([
      ...humanTurn("2026-12-17T00:00:00Z"),
      record("step/start", {}),
      ...humanTurn("2026-12-17T00:00:05Z"),
      record("step/start", {}),
    ]);
    expect(views).toHaveLength(2);
    expect(views[0].running).toBe(false);
    expect(views[0].interrupted).toBe(true);
    expect(views[1].running).toBe(true);
    expect(views[1].interrupted).toBe(false);
  });
});

