import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { deriveGoal, goalBanner, goalRounds } from "../../src/core/goals";

let seq = 0;
function record(type: string, payload: Record<string, unknown> = {}): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

function goal(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    id: "g1",
    revision: 1,
    objective: "把壳做完",
    phase: "active",
    max_rounds: 8,
    rounds_started: 0,
    ...overrides,
  };
}

describe("goals", () => {
  it("最后一条 goal/updated 决定快照，null 或缺失即清除", () => {
    seq = 0;
    const snap = deriveGoal([record("goal/updated", { goal: goal() })]);
    expect(snap).toMatchObject({ revision: 1, phase: "active", maxRounds: 8 });
    expect(deriveGoal([record("goal/updated", { goal: goal() }), record("goal/updated", { goal: null })])).toBeNull();
    expect(deriveGoal([record("goal/updated", {})])).toBeNull();
  });

  it("轮次取 source.round，cap 按 revision 匹配快照", () => {
    seq = 0;
    const records = [
      record("goal/updated", { goal: goal({ revision: 1, max_rounds: 8 }) }),
      record("user/message", { source: { kind: "goal", revision: 1, round: 1 }, blocks: [] }),
      record("goal/updated", { goal: goal({ revision: 2, max_rounds: 5 }) }),
      record("user/message", { source: { kind: "goal", revision: 2, round: 2 }, blocks: [] }),
      record("user/message", { source: { kind: "goal", revision: 99, round: 3 }, blocks: [] }),
    ];
    expect(goalRounds(records).map((item) => [item.round, item.cap])).toEqual([
      [1, 8],
      [2, 5],
      [3, 5],
    ]);
  });

  it("revision 不当轮次", () => {
    seq = 0;
    const records = [
      record("goal/updated", { goal: goal({ revision: 7 }) }),
      record("user/message", { source: { kind: "goal", revision: 7, round: 1 }, blocks: [] }),
    ];
    expect(goalRounds(records)[0].round).toBe(1);
  });

  it("四类 durable 终态横幅与进度", () => {
    expect(goalBanner({ ...deriveGoal([record("goal/updated", { goal: goal({ phase: "paused" }) })])! })).toEqual({
      text: "目标已暂停",
      detail: null,
    });
    expect(
      goalBanner({
        ...deriveGoal([
          record("goal/updated", {
            goal: goal({ phase: "blocked", blocked_reason: { code: "round-limit", message: "到顶了" } }),
          }),
        ])!,
      }),
    ).toEqual({ text: "已用尽", detail: "到顶了" });
    expect(
      goalBanner({
        ...deriveGoal([
          record("goal/updated", {
            goal: goal({ phase: "blocked", blocked_reason: { code: "model-reported", message: "做不了" } }),
          }),
        ])!,
      }),
    ).toEqual({ text: "目标已阻塞", detail: "做不了" });
    expect(goalBanner(deriveGoal([record("goal/updated", { goal: goal({ phase: "complete" }) })]))).toEqual({
      text: "目标已完成",
      detail: null,
    });
    expect(goalBanner(deriveGoal([record("goal/updated", { goal: goal({ phase: "active" }) })]))).toBeNull();
  });
});
