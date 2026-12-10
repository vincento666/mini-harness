import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { deriveTodos, todoCounts, todoSummary } from "../../src/core/todos";

let seq = 0;
function record(type: string, payload: Record<string, unknown> = {}): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

function todos(items: unknown): Record<string, unknown> {
  return { items };
}

describe("todos", () => {
  it("整表替换而非累加", () => {
    seq = 0;
    const records = [
      record("todo/updated", todos([
        { id: "1", text: "a", status: "pending" },
        { id: "2", text: "b", status: "in_progress" },
        { id: "3", text: "c", status: "completed" },
      ])),
      record("todo/updated", todos([{ id: "9", text: "last", status: "pending" }])),
    ];
    expect(deriveTodos(records)).toEqual([{ id: "9", text: "last", status: "pending" }]);
  });

  it("turn/start 清空上一轮", () => {
    seq = 0;
    const records = [
      record("todo/updated", todos([{ id: "1", text: "a", status: "pending" }])),
      record("turn/start", { turn_id: "t" }),
    ];
    expect(deriveTodos(records)).toEqual([]);
  });

  it("忽略 projection 帧与非法项，缺省状态为 pending", () => {
    seq = 0;
    const records = [
      record("session/projection", { todos: [{ id: "p", text: "projection", status: "completed" }] }),
      record("todo/updated", todos([
        { id: "1", text: "a" },
        { id: 2, text: "bad" },
        { id: "3", text: "c", status: "unknown" },
      ])),
    ];
    expect(deriveTodos(records)).toEqual([
      { id: "1", text: "a", status: "pending" },
      { id: "3", text: "c", status: "pending" },
    ]);
  });

  it("计数零段省略", () => {
    const items = [
      { id: "1", text: "a", status: "completed" as const },
      { id: "2", text: "b", status: "in_progress" as const },
      { id: "3", text: "c", status: "in_progress" as const },
    ];
    const counts = todoCounts(items);
    expect(counts).toEqual({ completed: 1, inProgress: 2, pending: 0 });
    expect(todoSummary(counts)).toBe("1 完成 · 2 进行中");
    expect(todoSummary(todoCounts([]))).toBe("");
  });
});
