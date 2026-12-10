import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { deriveFileChanges } from "../../src/core/files";
import { deriveFences } from "../../src/core/fences";
import { deriveGoal, goalRounds } from "../../src/core/goals";
import { parseLinks } from "../../src/core/links";
import { deriveTodos } from "../../src/core/todos";

const fixture = readFileSync(new URL("../fixtures/s2-goal-real.jsonl", import.meta.url), "utf8");

function records(): EventRecord[] {
  return fixture
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => JSON.parse(line) as EventRecord);
}

function beforeFirstTurnEnd(items: EventRecord[]): EventRecord[] {
  const end = items.findIndex((record) => record.type === "turn/end");
  return items.slice(0, end);
}

describe("真实端点 durable 帧快照（qwen/qwen4-35b-a3b）", () => {
  it("帧序列包含两轮目标与用尽终态", () => {
    const events = records();
    expect(events).toHaveLength(25);
    expect(events.map((record) => record.type)).toEqual([
      "session/start",
      "turn/start",
      "user/message",
      "tool/call",
      "goal/updated",
      "tool/result",
      "tool/call",
      "tool/result",
      "todo/updated",
      "tool/call",
      "tool/result",
      "tool/call",
      "tool/result",
      "tool/call",
      "tool/result",
      "turn/end",
      "turn/start",
      "user/message",
      "goal/updated",
      "turn/end",
      "turn/start",
      "user/message",
      "goal/updated",
      "turn/end",
      "goal/updated",
    ]);
  });

  it("todos 在人类轮为 3 项，自动轮 turn/start 后清空", () => {
    const events = records();
    expect(deriveTodos(beforeFirstTurnEnd(events)).map((item) => item.status)).toEqual([
      "completed",
      "in_progress",
      "pending",
    ]);
    expect(deriveTodos(events)).toEqual([]);
  });

  it("[轮 n/cap] 取 source.round 与当期 max_rounds", () => {
    expect(goalRounds(records()).map((round) => [round.round, round.cap])).toEqual([
      [1, 2],
      [2, 2],
    ]);
  });

  it("目标终态为 blocked/round-limit", () => {
    expect(deriveGoal(records())).toMatchObject({
      phase: "blocked",
      maxRounds: 2,
      roundsStarted: 2,
      blockedReason: { code: "round-limit" },
    });
  });

  it("文件变更路径集合与行级统计", () => {
    const events = records();
    const changes = deriveFileChanges(events);
    expect(changes.order).toEqual(["notes2.txt"]);
    // 该路径的首个写操作是未经 read 的 write，聚合层没有基线，只计新增。
    const aggregate = changes.byPath.get("notes2.txt");
    expect(aggregate).toMatchObject({ before: null, added: 3, removed: 0, truncated: false });
    expect(aggregate?.after).toBe("alpha\nBETA\ngamma");

    // 随后的 edit 自身有 read 基线，单次调用 diff 为 +1 −1。
    const editCall = events.find(
      (record) => record.type === "tool/call" && record.payload.name === "edit",
    );
    expect(editCall).toBeDefined();
    const diff = changes.byCall.get(String(editCall?.payload.tool_call_id));
    expect(diff).toMatchObject({ before: "alpha\nbeta\ngamma", added: 1, removed: 1 });
  });

  it("真实帧没有围栏事件", () => {
    expect(deriveFences(records())).toEqual([]);
  });

  it("非法/未知 payload 不崩", () => {
    const base = { schema_version: 2, session_id: "x", ts: "2026-12-10T00:00:00Z" };
    const malformed: EventRecord[] = [
      { ...base, seq: 0, type: "todo/updated", payload: { items: "not-an-array" } },
      { ...base, seq: 1, type: "goal/updated", payload: { goal: 42 } },
      { ...base, seq: 2, type: "tool/result", payload: { tool_call_id: "missing", outcome: "OK" } },
      { ...base, seq: 3, type: "error/fence", payload: { code: 7 } },
      { ...base, seq: 4, type: "user/message", payload: { source: [], content: "<b>hi</b>" } },
    ];
    expect(() => {
      deriveTodos(malformed);
      deriveGoal(malformed);
      goalRounds(malformed);
      deriveFileChanges(malformed);
      deriveFences(malformed);
    }).not.toThrow();
    expect(deriveTodos(malformed)).toEqual([]);
    expect(deriveGoal(malformed)).toBeNull();
    expect(deriveFences(malformed)).toEqual([]);
  });

  it("HTML payload 按文本处理，不生成链接或 HTML 注入", () => {
    const html = '<img src=x onerror=alert(1)> [x](javascript:alert(2))';
    expect(parseLinks(html)).toEqual([
      { kind: "text", text: '<img src=x onerror=alert(1)> ' },
      { kind: "text", text: "[x](javascript:alert(2))" },
    ]);
  });
});
