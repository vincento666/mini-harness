import { describe, expect, it } from "vitest";
import { relativeTime, stampTime } from "../../src/core/time";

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

describe("stampTime", () => {
  it("按本地时区写「月 日 时:分」，月日不补零、时分补零", () => {
    expect(stampTime(new Date(2026, 11, 15, 17, 0).toISOString())).toBe("12 月 15 日 17:00");
    expect(stampTime(new Date(2026, 0, 5, 8, 7).toISOString())).toBe("1 月 5 日 08:07");
  });

  it("坏值给空串（调用方不渲染时间行）", () => {
    expect(stampTime("not-a-date")).toBe("");
  });
});
