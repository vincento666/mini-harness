import { describe, expect, it } from "vitest";
import type { EventRecord } from "../src/core/events";
import type { CanvasEntry } from "../src/core/groups";
import {
  collapseAction,
  deriveInteractions,
  hasFinalSummary,
  interactionDurationMs,
  interactionMeta,
  interactionSummaryMeta,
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

function toolCall(name: string, args: Record<string, unknown> = {}): EventRecord {
  const callId = `call-${counter}-${name}`;
  return record("tool/call", { name, tool_call_id: callId, arguments: args });
}

function toolOk(call: EventRecord): EventRecord {
  return record("tool/result", {
    tool_call_id: call.payload.tool_call_id,
    outcome: "OK",
    content: "",
  });
}

function view(partial: Partial<InteractionView> = {}): InteractionView {
  return {
    index: 1,
    startSeq: 0,
    endSeq: 1,
    running: false,
    interrupted: false,
    stopReason: "MODEL_COMPLETED",
    metrics: {
      turns: 1,
      steps: 1,
      toolCalls: 0,
      editedFiles: 0,
      reads: 0,
      writes: 0,
      commands: 0,
      startedAt: "2026-12-17T00:00:00Z",
      endedAt: "2026-12-17T00:00:05Z",
    },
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
    view: {
      kind: "turn-group",
      turn,
      seq,
      running: false,
      startedAt: "2026-12-17T00:00:00Z",
      endedAt: "2026-12-17T00:00:02Z",
      steps: 1,
      toolCalls: 0,
      counts: {},
      stats: { editedPaths: [], readFiles: 0, commands: 0 },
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
    expect(views[0].metrics.turns).toBe(1);
    expect(views[1].metrics.turns).toBe(1);
    expect(views[1].metrics.steps).toBe(1);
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
    expect(views[0].metrics.turns).toBe(2);
    expect(views[0].metrics.steps).toBe(2);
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

describe("deriveInteractions 指标", () => {
  it("轮、步、工具、读写命令都落在交互边界内", () => {
    counter = 0;
    const read = toolCall("read", { file_path: "./notes.txt" });
    const write = toolCall("write", { file_path: "src/a.ts" });
    const bash = toolCall("bash", { command: "npm test" });
    const records = [
      ...humanTurn("2026-12-17T00:00:00Z"),
      record("step/start", {}),
      read,
      toolOk(read),
      record("step/start", {}),
      write,
      toolOk(write),
      bash,
      toolOk(bash),
      record("turn/end", { steps: 2, tool_calls: 3 }, "2026-12-17T00:00:09Z"),
    ];
    const [item] = deriveInteractions(records);
    expect(item.metrics.turns).toBe(1);
    expect(item.metrics.steps).toBe(2);
    expect(item.metrics.toolCalls).toBe(3);
    expect(item.metrics.reads).toBe(1);
    expect(item.metrics.writes).toBe(1);
    expect(item.metrics.commands).toBe(1);
    expect(item.metrics.editedFiles).toBe(1);
    expect(item.metrics.startedAt).toBe("2026-12-17T00:00:00Z");
    expect(item.metrics.endedAt).toBe("2026-12-17T00:00:09Z");
  });

  it("修改文件数按成功写入的路径去重，失败结果不计", () => {
    counter = 0;
    const first = toolCall("edit", { file_path: "./src/a.ts" });
    const again = toolCall("write", { file_path: "src/a.ts" });
    const failed = toolCall("write", { file_path: "src/b.ts" });
    const records = [
      ...humanTurn(),
      first,
      toolOk(first),
      again,
      toolOk(again),
      failed,
      record("tool/result", { tool_call_id: failed.payload.tool_call_id, outcome: "ERROR" }),
      record("turn/end", { steps: 1, tool_calls: 3 }),
    ];
    expect(deriveInteractions(records)[0].metrics.editedFiles).toBe(1);
  });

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

  it("total 用时按交互首轮起点到最后收尾量", () => {
    counter = 0;
    const [item] = deriveInteractions([
      ...humanTurn("2026-12-17T00:00:00Z"),
      record("turn/end", { steps: 1, tool_calls: 0 }, "2026-12-17T00:00:07Z"),
    ]);
    expect(interactionDurationMs(item, 0)).toBe(7_000);
    expect(interactionMeta(item).map((metric) => metric.text)).toEqual([
      "1 轮",
      "0 步",
      "0 次工具调用",
      "0 个文件",
      "读 0 · 写 0 · 命令 0",
    ]);
    expect(interactionSummaryMeta(item).map((metric) => metric.text)).toEqual([
      "0 次工具调用",
      "0 个文件",
    ]);
  });

  it("进行中的用时按 nowMs 取，不收口", () => {
    counter = 0;
    const [item] = deriveInteractions([...humanTurn("2026-12-17T00:00:00Z")]);
    expect(interactionDurationMs(item, Date.parse("2026-12-17T00:00:04Z"))).toBe(4_000);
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
    expect(views[1].metrics.steps).toBe(1);
  });
});

describe("collapseAction 自动折叠时机", () => {
  it("还在跑就不折叠", () => {
    expect(collapseAction(undefined, true, false, false)).toBe("none");
    expect(collapseAction(true, true, false, false)).toBe("none");
  });

  it("续轮回来（折叠过之后又开跑）回到展开", () => {
    expect(collapseAction(false, true, false, false)).toBe("open");
  });

  it("新一轮开跑回到展开并取消待折叠", () => {
    expect(collapseAction(false, true, true, false)).toBe("open");
  });

  it("刚收口延后折叠，等 grace 内的续轮", () => {
    expect(collapseAction(true, false, false, false)).toBe("defer");
  });

  it("目标已完成立即折叠", () => {
    expect(collapseAction(true, false, false, true)).toBe("collapse");
  });

  it("一开始就是结束态不触发折叠动作", () => {
    expect(collapseAction(undefined, false, false, false)).toBe("none");
  });
});
