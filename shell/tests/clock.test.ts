// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { startClock } from "../src/runtime/clock";

let visibility: "visible" | "hidden" = "visible";

function setVisibility(next: "visible" | "hidden"): void {
  visibility = next;
}

beforeEach(() => {
  vi.useFakeTimers();
  setVisibility("visible");
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => visibility,
  });
});

afterEach(() => {
  vi.useRealTimers();
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => "visible",
  });
});

describe("startClock", () => {
  it("隐藏标签页不 tick，可见后每秒一次，stop 后归零", () => {
    setVisibility("hidden");
    const ticks = vi.fn();
    const stop = startClock(ticks);
    vi.advanceTimersByTime(3000);
    expect(ticks).toHaveBeenCalledTimes(0);

    setVisibility("visible");
    vi.advanceTimersByTime(1000);
    expect(ticks).toHaveBeenCalledTimes(1);

    stop();
    vi.advanceTimersByTime(3000);
    expect(ticks).toHaveBeenCalledTimes(1);
  });

  it("可见时首次立即 tick", () => {
    const ticks = vi.fn();
    startClock(ticks);
    expect(ticks).toHaveBeenCalledTimes(1);
  });
});
