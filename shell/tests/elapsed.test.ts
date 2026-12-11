import { describe, expect, it } from "vitest";
import { formatElapsed } from "../src/core/elapsed";

describe("formatElapsed", () => {
  it("向上取整到秒，不足 1s 也显示 1s", () => {
    expect(formatElapsed(0)).toBe("1s");
    expect(formatElapsed(999)).toBe("1s");
    expect(formatElapsed(1_000)).toBe("1s");
    expect(formatElapsed(1_001)).toBe("2s");
    expect(formatElapsed(12_400)).toBe("13s");
  });

  it("无前导零", () => {
    expect(formatElapsed(5_000)).toBe("5s");
    expect(formatElapsed(60_400)).toBe("61s");
  });

  it("负值夹 0", () => {
    expect(formatElapsed(-5)).toBe("1s");
    expect(formatElapsed(-12_400)).toBe("1s");
  });
});
