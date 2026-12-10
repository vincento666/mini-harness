import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { pageRecords } from "../../src/core/paging";

let seq = 0;
function record(type: string, payload: Record<string, unknown> = {}): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-1",
    seq: seq++,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

function businessCount(records: readonly EventRecord[]): number {
  return records.filter((item) => item.type !== "assistant/chunk").length;
}

describe("pageRecords", () => {
  it("超过 2000 时按 turn/start 整轮截头并报折叠轮数", () => {
    seq = 0;
    const records: EventRecord[] = [];
    for (let turn = 1; turn <= 100; turn += 1) {
      records.push(record("turn/start", { turn_id: `t${turn}` }));
      for (let line = 0; line < 24; line += 1) {
        records.push(record("user/message", { content: `t${turn}-${line}` }));
      }
    }

    const paged = pageRecords(records);

    expect(businessCount(records)).toBe(2500);
    expect(businessCount(paged.records)).toBeLessThanOrEqual(2000);
    expect(paged.foldedTurns).toBe(20);
    expect(paged.records[0]?.type).toBe("turn/start");
    expect(paged.records[0]?.payload).toEqual({ turn_id: "t21" });
  });

  it("assistant/chunk 不计入阈值", () => {
    seq = 0;
    const records: EventRecord[] = [];
    for (let turn = 1; turn <= 100; turn += 1) {
      records.push(record("turn/start", { turn_id: `t${turn}` }));
      records.push(record("user/message", { content: "hi" }));
      for (let chunk = 0; chunk < 30; chunk += 1) {
        records.push(record("assistant/chunk", { text: "x" }));
      }
    }

    const paged = pageRecords(records);

    expect(businessCount(records)).toBe(200);
    expect(paged.foldedTurns).toBe(0);
    expect(paged.records).toHaveLength(records.length);
  });

  it("最新一轮自身超过 2000 也保留，不清空", () => {
    seq = 0;
    const records: EventRecord[] = [record("turn/start", { turn_id: "t1" })];
    for (let line = 0; line < 2100; line += 1) {
      records.push(record("user/message", { content: String(line) }));
    }

    const paged = pageRecords(records);

    expect(paged.foldedTurns).toBe(0);
    expect(paged.records).toHaveLength(records.length);
  });

  it("未超阈值时原样返回", () => {
    seq = 0;
    const records = [record("turn/start"), record("user/message", { content: "a" })];

    const paged = pageRecords(records);

    expect(paged.foldedTurns).toBe(0);
    expect(paged.records).toEqual(records);
  });
});
