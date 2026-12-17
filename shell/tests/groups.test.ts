import { describe, expect, it } from "vitest";
import {
  categoryOf,
  closedLabel,
  endLabelOf,
  groupCanvas,
  metaOf,
  titleOf,
  type TurnGroupRow,
} from "../src/core/groups";
import type { TranscriptRow } from "../src/core/transcript";

function group(partial: Partial<TurnGroupRow> = {}): TurnGroupRow {
  return {
    kind: "turn-group",
    turn: 1,
    seq: 0,
    running: false,
    startedAt: "2026-12-10T00:00:00Z",
    endedAt: "2026-12-10T00:00:07Z",
    steps: 3,
    toolCalls: 4,
    counts: {},
    stats: { editedPaths: [], readFiles: 0, commands: 0 },
    liveCategory: null,
    stopReason: null,
    ...partial,
  };
}

function message(text: string, seq: number): TranscriptRow {
  return { kind: "message", role: "assistant", text, seq, interrupted: false };
}

function reasoning(seq: number): TranscriptRow {
  return { kind: "reasoning", text: "想", running: false, seq };
}

function retry(seq: number): TranscriptRow {
  return { kind: "retry", attempt: 2, state: "retried", seq };
}

describe("categoryOf", () => {
  it("映射 mini 工具集到分类", () => {
    expect(categoryOf("read")).toBe("read");
    expect(categoryOf("grep")).toBe("search");
    expect(categoryOf("glob")).toBe("search");
    expect(categoryOf("memory")).toBe("search");
    expect(categoryOf("write")).toBe("write");
    expect(categoryOf("edit")).toBe("edit");
    expect(categoryOf("apply_patch")).toBe("edit");
    expect(categoryOf("bash")).toBe("commands");
    expect(categoryOf("subagent")).toBe("subagents");
    expect(categoryOf("todo")).toBe("plan");
    expect(categoryOf("get_todos")).toBe("plan");
    expect(categoryOf("update_goal")).toBe("plan");
    expect(categoryOf("ask_user")).toBe("questions");
  });

  it("未登记的工具落 tools", () => {
    expect(categoryOf("skill")).toBe("tools");
    expect(categoryOf("never-registered")).toBe("tools");
  });

  it("结束态标签按分类查表，子行标题与聚合标题共用一套字符串", () => {
    expect(closedLabel("commands")).toBe("已执行命令");
    expect(closedLabel("edit")).toBe("已编辑文件");
    expect(closedLabel("tools")).toBe("已调用工具");
  });
});

describe("titleOf 结束态聚合", () => {
  it("零分类为已完成分析", () => {
    expect(titleOf(group())).toBe("已完成分析");
  });

  it("一类取结束标签", () => {
    expect(titleOf(group({ counts: { read: 5 } }))).toBe("已读取文件");
    expect(titleOf(group({ counts: { commands: 1 } }))).toBe("已执行命令");
  });

  it("两类用 A和B，第二个「已」省略", () => {
    expect(titleOf(group({ counts: { commands: 2, read: 1 } }))).toBe(
      "已执行命令和读取文件",
    );
    expect(titleOf(group({ counts: { read: 1, commands: 2 } }))).toBe(
      "已执行命令和读取文件",
    );
  });

  it("三类并列，计数降序", () => {
    expect(titleOf(group({ counts: { read: 3, edit: 1, commands: 2 } }))).toBe(
      "已读取文件、已执行命令和已编辑文件",
    );
  });

  it("超过三类取前三加等", () => {
    expect(titleOf(group({ counts: { read: 4, commands: 3, search: 2, write: 1 } }))).toBe(
      "已读取文件、已执行命令和已搜索代码等",
    );
  });

  it("同数按固定类序（read → search → write → edit → commands）", () => {
    expect(
      titleOf(group({ counts: { commands: 1, edit: 1, write: 1, search: 1, read: 1 } })),
    ).toBe("已读取文件、已搜索代码和已写入文件等");
  });

  it("标题不含计数", () => {
    expect(titleOf(group({ counts: { read: 42 } }))).not.toMatch(/\d/);
    expect(titleOf(group({ counts: { commands: 2, read: 1 } }))).not.toMatch(/\d/);
  });
});

describe("titleOf 运行态", () => {
  it("有工具在跑时取该分类的运行标签", () => {
    expect(titleOf(group({ running: true, liveCategory: "commands" }))).toBe("正在运行命令");
  });

  it("没有工具在跑时不算结束态聚合", () => {
    expect(titleOf(group({ running: true, counts: { read: 3 } }))).toBe("正在分析请求");
  });
});

describe("metaOf 结束态", () => {
  const startedAt = "2026-12-10T00:00:00Z";

  it("给用时、步数、工具调用与该轮统计", () => {
    const row = group({
      startedAt,
      endedAt: "2026-12-10T00:00:07Z",
      steps: 3,
      toolCalls: 4,
      stats: { editedPaths: ["a.ts"], readFiles: 1, commands: 1 },
    });
    expect(metaOf(row)).toBe(
      "用时 7s · 3 步 · 4 次工具调用 · 已编辑 1 个文件 · 已读取 1 个文件 · 已执行 1 条命令",
    );
  });

  it("零项省略：只读一次不提命令与编辑", () => {
    const row = group({ stats: { editedPaths: [], readFiles: 1, commands: 0 } });
    const meta = metaOf(row);
    expect(meta).toContain("已读取 1 个文件");
    expect(meta).not.toContain("已执行");
    expect(meta).not.toContain("已编辑");
  });

  it("格式匹配元信息判据", () => {
    expect(metaOf(group())).toMatch(/用时 \d+s · \d+ 步 · \d+ 次工具调用/);
  });
});

describe("endLabelOf 收口状态", () => {
  it("正常收尾两值与缺省都写已完成", () => {
    expect(endLabelOf(group({ stopReason: "MODEL_COMPLETED" }))).toBe("已完成");
    expect(endLabelOf(group({ stopReason: "TOOL_CALLS" }))).toBe("已完成");
    expect(endLabelOf(group())).toBe("已完成");
  });

  it("非正常收尾各自说清为什么停", () => {
    expect(endLabelOf(group({ stopReason: "MAX_STEPS" }))).toBe("已达步数上限");
    expect(endLabelOf(group({ stopReason: "FENCE_DENIED" }))).toBe("被围栏拒绝");
    expect(endLabelOf(group({ stopReason: "ABORTED" }))).toBe("已中止");
    expect(endLabelOf(group({ stopReason: "PROVIDER_ERROR" }))).toBe("模型出错");
    expect(endLabelOf(group({ stopReason: "CONTEXT_WINDOW_EXCEEDED" }))).toBe("上下文超限");
  });

  it("沙箱拦截优先于 stop_reason", () => {
    expect(endLabelOf(group({ stopReason: "FENCE_DENIED", blocked: true }))).toBe("被沙箱拦截");
  });
});

describe("groupCanvas", () => {
  it("全折叠时只留消息与轮首父行", () => {
    const first = group({ turn: 1, seq: 0 });
    const second = group({ turn: 2, seq: 4, running: true });
    const entries = groupCanvas(
      [first, reasoning(1), message("答", 2), retry(3), second, message("问", 4)],
      new Set<number>(),
    );

    expect(entries).toEqual([
      { kind: "group-footer", view: first, open: false },
      { kind: "row", row: message("答", 2) },
      { kind: "group-footer", view: second, open: false },
      { kind: "row", row: message("问", 4) },
    ]);
  });

  it("展开一轮只多出该轮子行，标题行始终在轮首", () => {
    const first = group({ turn: 1, seq: 0 });
    const second = group({ turn: 2, seq: 4, running: true });
    const entries = groupCanvas(
      [first, reasoning(1), message("答", 2), retry(3), second, message("问", 4)],
      new Set([1]),
    );

    expect(entries).toEqual([
      { kind: "group-footer", view: first, open: true },
      { kind: "group-child", row: reasoning(1), turn: 1 },
      { kind: "row", row: message("答", 2) },
      { kind: "group-child", row: retry(3), turn: 1 },
      { kind: "group-footer", view: second, open: false },
      { kind: "row", row: message("问", 4) },
    ]);
  });

  it("轮外过程行仍是普通行", () => {
    const entries = groupCanvas([reasoning(1), group({ turn: 1, seq: 2 })], new Set<number>());
    expect(entries).toEqual([
      { kind: "row", row: reasoning(1) },
      { kind: "group-footer", view: group({ turn: 1, seq: 2 }), open: false },
    ]);
  });
});
