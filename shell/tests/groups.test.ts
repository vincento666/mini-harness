import { describe, expect, it } from "vitest";
import { categoryOf, groupCanvas, metaOf, titleOf, type TurnGroupRow } from "../src/core/groups";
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
});

describe("titleOf 结束态聚合", () => {
  it("零分类为已完成分析", () => {
    expect(titleOf(group(), null)).toBe("已完成分析");
  });

  it("一类取结束标签", () => {
    expect(titleOf(group({ counts: { read: 5 } }), null)).toBe("已读取文件");
    expect(titleOf(group({ counts: { commands: 1 } }), null)).toBe("已执行命令");
  });

  it("两类用 A和B，第二个「已」省略", () => {
    expect(titleOf(group({ counts: { commands: 2, read: 1 } }), null)).toBe(
      "已执行命令和读取文件",
    );
    expect(titleOf(group({ counts: { read: 1, commands: 2 } }), null)).toBe(
      "已执行命令和读取文件",
    );
  });

  it("三类并列，计数降序", () => {
    expect(titleOf(group({ counts: { read: 3, edit: 1, commands: 2 } }), null)).toBe(
      "已读取文件、已执行命令和已编辑文件",
    );
  });

  it("超过三类取前三加等", () => {
    expect(
      titleOf(group({ counts: { read: 4, commands: 3, search: 2, write: 1 } }), null),
    ).toBe("已读取文件、已执行命令和已搜索代码等");
  });

  it("同数按固定类序（read → search → write → edit → commands）", () => {
    expect(
      titleOf(group({ counts: { commands: 1, edit: 1, write: 1, search: 1, read: 1 } }), null),
    ).toBe("已读取文件、已搜索代码和已写入文件等");
  });

  it("标题不含计数", () => {
    expect(titleOf(group({ counts: { read: 42 } }), null)).not.toMatch(/\d/);
    expect(titleOf(group({ counts: { commands: 2, read: 1 } }), null)).not.toMatch(/\d/);
  });
});

describe("titleOf 运行态", () => {
  it("有工具在跑时取该分类的运行标签", () => {
    expect(titleOf(group({ running: true, liveCategory: "commands" }), "commands")).toBe(
      "正在运行命令",
    );
  });

  it("没有工具在跑时不算结束态聚合", () => {
    expect(titleOf(group({ running: true, counts: { read: 3 } }), null)).toBe("正在分析请求");
  });
});

describe("metaOf", () => {
  const startedAt = "2026-12-10T00:00:00Z";

  it("运行中只显示秒数与省略号", () => {
    const row = group({ running: true, startedAt });
    expect(metaOf(row, Date.parse("2026-12-10T00:00:12Z"))).toBe("· 12s···");
    expect(metaOf(row, Date.parse("2026-12-10T00:00:12Z"))).toMatch(/· \d+s···$/);
  });

  it("结束态给用时、步数、工具调用与该轮统计", () => {
    const row = group({
      startedAt,
      endedAt: "2026-12-10T00:00:07Z",
      steps: 3,
      toolCalls: 4,
      stats: { editedPaths: ["a.ts"], readFiles: 1, commands: 1 },
    });
    expect(metaOf(row, Date.parse("2026-12-10T01:00:00Z"))).toBe(
      "用时 7s · 3 步 · 4 次工具调用 · 已编辑 1 个文件 · 已读取 1 个文件 · 已执行 1 条命令",
    );
  });

  it("零项省略：只读一次不提命令与编辑", () => {
    const row = group({ stats: { editedPaths: [], readFiles: 1, commands: 0 } });
    const meta = metaOf(row, Date.parse("2026-12-10T00:00:07Z"));
    expect(meta).toContain("已读取 1 个文件");
    expect(meta).not.toContain("已执行");
    expect(meta).not.toContain("已编辑");
  });

  it("结束态格式匹配元信息判据", () => {
    expect(metaOf(group(), Date.parse("2026-12-10T00:00:07Z"))).toMatch(
      /用时 \d+s · \d+ 步 · \d+ 次工具调用/,
    );
  });
});

describe("groupCanvas", () => {
  it("全折叠时只留消息与轮尾父行", () => {
    const first = group({ turn: 1, seq: 0 });
    const second = group({ turn: 2, seq: 4, running: true });
    const entries = groupCanvas(
      [first, reasoning(1), message("答", 2), retry(3), second, message("问", 4)],
      new Set<number>(),
    );

    expect(entries).toEqual([
      { kind: "row", row: message("答", 2) },
      { kind: "group-footer", view: first, open: false },
      { kind: "row", row: message("问", 4) },
      { kind: "group-footer", view: second, open: false },
    ]);
  });

  it("展开一轮只多出该轮子行，消息位置不变", () => {
    const first = group({ turn: 1, seq: 0 });
    const second = group({ turn: 2, seq: 4, running: true });
    const entries = groupCanvas(
      [first, reasoning(1), message("答", 2), retry(3), second, message("问", 4)],
      new Set([1]),
    );

    expect(entries).toEqual([
      { kind: "group-child", row: reasoning(1), turn: 1 },
      { kind: "row", row: message("答", 2) },
      { kind: "group-child", row: retry(3), turn: 1 },
      { kind: "group-footer", view: first, open: true },
      { kind: "row", row: message("问", 4) },
      { kind: "group-footer", view: second, open: false },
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
