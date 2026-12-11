import { afterEach, describe, expect, it, vi } from "vitest";
import { REPLAY_INTERVAL_MS, startReplayTicks } from "../../src/runtime/replay";

describe("startReplayTicks", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("按 seq 逐个推进并在最后一个后结束", () => {
    vi.useFakeTimers();
    const ticks: number[] = [];
    const done = vi.fn();
    startReplayTicks({ seqs: [1, 3, 5], speed: 2, onTick: (seq) => ticks.push(seq), onDone: done });
    vi.advanceTimersByTime(REPLAY_INTERVAL_MS / 2 - 1);
    expect(ticks).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(ticks).toEqual([1]);
    vi.advanceTimersByTime(REPLAY_INTERVAL_MS / 2);
    expect(ticks).toEqual([1, 3]);
    vi.advanceTimersByTime(REPLAY_INTERVAL_MS / 2);
    expect(ticks).toEqual([1, 3, 5]);
    expect(done).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("1x/4x 节拍差 4 倍", () => {
    vi.useFakeTimers();
    const oneX: number[] = [];
    const fourX: number[] = [];
    startReplayTicks({ seqs: [1, 2, 3, 4], speed: 1, onTick: (seq) => oneX.push(seq), onDone: () => {} });
    startReplayTicks({ seqs: [1, 2, 3, 4], speed: 4, onTick: (seq) => fourX.push(seq), onDone: () => {} });
    vi.advanceTimersByTime(REPLAY_INTERVAL_MS);
    expect(oneX).toEqual([1]);
    expect(fourX).toEqual([1, 2, 3, 4]);
  });

  it("停止后不再有待触发 tick", () => {
    vi.useFakeTimers();
    const ticks: number[] = [];
    const stop = startReplayTicks({ seqs: [1, 2, 3], speed: 1, onTick: (seq) => ticks.push(seq), onDone: () => {} });
    vi.advanceTimersByTime(REPLAY_INTERVAL_MS);
    stop();
    expect(vi.getTimerCount()).toBe(0);
    vi.advanceTimersByTime(REPLAY_INTERVAL_MS * 5);
    expect(ticks).toEqual([1]);
  });
});
