import { describe, expect, it } from "vitest";
import { formatDuration, formatElapsed } from "../src/core/elapsed";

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

describe("formatDuration", () => {
  it("不足一分钟只写秒，1 秒下限", () => {
    expect(formatDuration(0)).toBe("1 秒");
    expect(formatDuration(9_000)).toBe("9 秒");
    expect(formatDuration(59_400)).toBe("59 秒");
  });

  it("分秒与整分都不带零位", () => {
    expect(formatDuration(60_000)).toBe("1 分");
    expect(formatDuration(317_000)).toBe("5 分 17 秒");
    expect(formatDuration(3_599_000)).toBe("59 分 59 秒");
  });

  it("超过一小时只写小时与分", () => {
    expect(formatDuration(3_600_000)).toBe("1 小时");
    expect(formatDuration(3_900_000)).toBe("1 小时 5 分");
    expect(formatDuration(10_800_000)).toBe("3 小时");
  });
});
