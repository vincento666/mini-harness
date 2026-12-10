import { describe, expect, it } from "vitest";
import {
  backoffSeconds,
  connectionEnded,
  connectionLive,
  connectionLost,
  initialConnection,
  MAX_BACKOFF_SECONDS,
} from "../../src/core/connection";

describe("connection", () => {
  it("退避按 1/2/4… 指数增长并以 30s 封顶", () => {
    expect([1, 2, 3, 4, 5, 6, 7].map(backoffSeconds)).toEqual([1, 2, 4, 8, 16, 30, 30]);
    expect(backoffSeconds(0)).toBe(1);
    expect(backoffSeconds(99)).toBe(MAX_BACKOFF_SECONDS);
  });

  it("打开成功后清零失败计数，断线累加", () => {
    let state = connectionLost(connectionLost(initialConnection));
    expect(state).toMatchObject({ status: "reconnecting", failures: 2 });

    state = connectionLive(state);
    expect(state).toMatchObject({ status: "live", failures: 0 });

    state = connectionLost(state);
    expect(state.failures).toBe(1);
  });

  it("stream/end 进终态并保留 reason/code", () => {
    const state = connectionEnded(connectionLive(initialConnection), "slow_consumer", null);
    expect(state).toMatchObject({
      status: "ended",
      endReason: "slow_consumer",
      endCode: null,
    });
  });
});
