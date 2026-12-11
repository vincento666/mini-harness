// @vitest-environment jsdom
import { renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { usePhaseClock } from "../src/components/usePhaseClock";

afterEach(() => {
  vi.restoreAllMocks();
});

interface Props {
  key: string | null;
  nowMs: number;
}

function mount(initialProps: Props) {
  return renderHook(({ key, nowMs }: Props) => usePhaseClock(key, nowMs), { initialProps });
}

describe("usePhaseClock", () => {
  it("首见即锚定，nowMs 推进不改锚点", () => {
    vi.spyOn(Date, "now").mockReturnValue(1_000);
    const { result, rerender } = mount({ key: "turn:1", nowMs: 1_000 });
    expect(result.current).toBe(0);
    rerender({ key: "turn:1", nowMs: 4_500 });
    expect(result.current).toBe(3_500);
  });

  it("key 变即重锚：turn:1 → turn:2", () => {
    const now = vi.spyOn(Date, "now").mockReturnValue(1_000);
    const { result, rerender } = mount({ key: "turn:1", nowMs: 1_000 });
    rerender({ key: "turn:1", nowMs: 2_000 });
    expect(result.current).toBe(1_000);

    now.mockReturnValue(2_000);
    rerender({ key: "turn:2", nowMs: 2_000 });
    expect(result.current).toBe(0);
    rerender({ key: "turn:2", nowMs: 5_000 });
    expect(result.current).toBe(3_000);
  });

  it("相位换词重锚：phase:thinking:5 → phase:tool:9", () => {
    const now = vi.spyOn(Date, "now").mockReturnValue(1_000);
    const { result, rerender } = mount({ key: "phase:thinking:5", nowMs: 1_000 });
    rerender({ key: "phase:thinking:5", nowMs: 3_000 });
    expect(result.current).toBe(2_000);

    now.mockReturnValue(3_000);
    rerender({ key: "phase:tool:9", nowMs: 3_000 });
    expect(result.current).toBe(0);
  });

  it("key 为 null 时返回 null 且不计时", () => {
    const { result, rerender } = mount({ key: null, nowMs: 0 });
    expect(result.current).toBeNull();
    rerender({ key: null, nowMs: 9_000 });
    expect(result.current).toBeNull();
  });
});
