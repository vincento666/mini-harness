import { describe, expect, it } from "vitest";
import {
  LAYOUT_DEFAULT,
  MAIN_MIN,
  RAIL_MAX,
  RAIL_MIN,
  SIDEBAR_MAX,
  SIDEBAR_MIN,
  clampLayout,
  clampRail,
  clampSidebar,
  parseLayout,
} from "../../src/core/layout";

describe("三栏宽度夹取", () => {
  it("默认值与原型 v10.3 三栏口径一致", () => {
    expect(LAYOUT_DEFAULT).toEqual({ sidebar: 264, rail: 424 });
  });

  it("左栏只在自身 min/max 内", () => {
    expect(clampSidebar(120, 1440, 424)).toBe(SIDEBAR_MIN);
    expect(clampSidebar(999, 1440, 424)).toBe(SIDEBAR_MAX);
    expect(clampSidebar(280, 1440, 424)).toBe(280);
  });

  it("窗口窄时上限让主会话区先保住 MAIN_MIN", () => {
    expect(clampSidebar(380, 1200, 424)).toBe(1200 - 424 - MAIN_MIN);
    expect(clampRail(760, 1200, 264)).toBe(1200 - 264 - MAIN_MIN);
  });

  it("上限也不会低于自身 min（再窄就把主区挤小，但不反向压到负数）", () => {
    expect(clampSidebar(200, 600, 424)).toBe(SIDEBAR_MIN);
    expect(clampRail(300, 600, 264)).toBe(RAIL_MIN);
  });

  it("右栏 min/max 生效", () => {
    expect(clampRail(120, 1600, 264)).toBe(RAIL_MIN);
    expect(clampRail(999, 1600, 264)).toBe(RAIL_MAX);
  });

  it("两份一起夹：先夹左栏再夹右栏，结果不会互斥", () => {
    const applied = clampLayout({ sidebar: 500, rail: 900 }, 1440);
    expect(applied.sidebar).toBe(SIDEBAR_MAX);
    expect(applied.rail).toBeLessThanOrEqual(RAIL_MAX);
    expect(applied.sidebar + applied.rail + MAIN_MIN).toBeLessThanOrEqual(1440);
  });

  it("坏存储逐项回落默认；非有限数不认", () => {
    expect(parseLayout(null)).toEqual(LAYOUT_DEFAULT);
    expect(parseLayout({ sidebar: "300", rail: 400 })).toEqual({ sidebar: 264, rail: 400 });
    expect(parseLayout({ sidebar: Number.NaN, rail: Number.POSITIVE_INFINITY })).toEqual(
      LAYOUT_DEFAULT,
    );
  });
});
