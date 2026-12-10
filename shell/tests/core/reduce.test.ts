import { describe, expect, it } from "vitest";
import type { DurableFrame, EphemeralFrame } from "../../src/core/events";
import { initialProjection, reduce } from "../../src/core/reduce";

function durable(seq: number, type = "user/message"): DurableFrame {
  return {
    kind: "durable",
    type,
    seq,
    record: {
      schema_version: 2,
      type,
      session_id: "s-1",
      seq,
      ts: "2026-12-10T00:00:00Z",
      payload: {},
    },
  };
}

describe("reduce", () => {
  it("同一帧喂两次只出现一次，游标取最大值", () => {
    const once = reduce(initialProjection, durable(7));
    const twice = reduce(once, durable(7));

    expect(twice.records).toHaveLength(1);
    expect(twice.lastSeq).toBe(7);
    expect(twice.records.map((record) => record.seq)).toEqual([7]);
  });

  it("乱序到达的旧帧被丢弃，游标不回退", () => {
    const state = reduce(reduce(initialProjection, durable(2)), durable(1));

    expect(state.records.map((record) => record.seq)).toEqual([2]);
    expect(state.lastSeq).toBe(2);
  });

  it("ephemeral 帧不移动游标也不进投影", () => {
    const delta: EphemeralFrame = {
      kind: "ephemeral",
      type: "model/delta",
      data: { text: "x" },
    };
    const state = reduce(reduce(initialProjection, durable(0)), delta);

    expect(state.records).toHaveLength(1);
    expect(state.lastSeq).toBe(0);
  });

  it("不修改传入的状态", () => {
    const before = reduce(initialProjection, durable(0));
    const snapshot = structuredClone(before);
    reduce(before, durable(1));

    expect(before).toEqual(snapshot);
    expect(initialProjection).toEqual({ lastSeq: -1, records: [], foldedTurns: 0 });
  });
});
