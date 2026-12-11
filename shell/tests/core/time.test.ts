import { describe, expect, it } from "vitest";
import { relativeTime } from "../../src/core/time";

const NOW = Date.parse("2026-12-11T12:00:00Z");

function ago(seconds: number): string {
  return new Date(NOW - seconds * 1000).toISOString();
}

describe("relativeTime", () => {
  it("一分钟内显示刚刚", () => {
    expect(relativeTime(ago(0), NOW)).toBe("刚刚");
    expect(relativeTime(ago(59), NOW)).toBe("刚刚");
  });

  it("分钟与小时取整", () => {
    expect(relativeTime(ago(60), NOW)).toBe("1 分钟前");
    expect(relativeTime(ago(90), NOW)).toBe("1 分钟前");
    expect(relativeTime(ago(3600), NOW)).toBe("1 小时前");
    expect(relativeTime(ago(7200), NOW)).toBe("2 小时前");
  });

  it("超过一天按天", () => {
    expect(relativeTime(ago(86400), NOW)).toBe("1 天前");
    expect(relativeTime(ago(86400 * 2 + 3600), NOW)).toBe("2 天前");
  });

  it("坏值与未来时间回落刚刚", () => {
    expect(relativeTime("not-a-date", NOW)).toBe("刚刚");
    expect(relativeTime(new Date(NOW + 60_000).toISOString(), NOW)).toBe("刚刚");
  });
});
