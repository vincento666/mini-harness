import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { reconcilePending, type PendingMessage } from "../../src/core/pending";

function message(seq: number, content: string): EventRecord {
  return {
    schema_version: 2,
    type: "user/message",
    session_id: "s-1",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload: { content },
  };
}

const pending: PendingMessage = { id: 1, content: "你好", queued: false, baselineSeq: 5 };

describe("reconcilePending", () => {
  it("基线之后出现同内容 durable 消息时收口", () => {
    expect(reconcilePending([pending], [message(6, "你好")])).toEqual([]);
  });

  it("基线之前（含基线）的同内容消息不算这一条", () => {
    expect(reconcilePending([pending], [message(5, "你好"), message(4, "你好")])).toEqual([
      pending,
    ]);
  });

  it("内容不同或不是 user/message 时保留", () => {
    const other: EventRecord = { ...message(7, "别的"), type: "tool/result" };
    expect(reconcilePending([pending], [message(7, "别的"), other])).toEqual([pending]);
  });
});
