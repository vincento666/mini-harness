/**
 * 三栏几何：左栏/右栏的拖拽夹取与持久化形状。
 *
 * 夹取同时受「自身 min/max」和「主会话区最小宽度」约束：窗口变窄时先压到下限，
 * 再不允许把主会话区挤到 `MAIN_MIN` 以下。拖拽与窗口 resize 走同一套函数。
 */

export interface LayoutWidths {
  sidebar: number;
  rail: number;
}

export const LAYOUT_DEFAULT: LayoutWidths = { sidebar: 240, rail: 320 };

export const SIDEBAR_MIN = 200;
export const SIDEBAR_MAX = 360;
export const RAIL_MIN = 260;
export const RAIL_MAX = 560;
/** 主会话区（标题 + 正文 + composer）的最小可用宽度。 */
export const MAIN_MIN = 420;

function clamp(value: number, min: number, max: number): number {
  return Math.round(Math.min(Math.max(value, min), max));
}

/** 左栏上限还要让主区放得下：`viewport - 右栏 - 主区最小宽`。 */
export function clampSidebar(width: number, viewport: number, rail: number): number {
  const max = Math.max(SIDEBAR_MIN, Math.min(SIDEBAR_MAX, viewport - rail - MAIN_MIN));
  return clamp(width, SIDEBAR_MIN, max);
}

export function clampRail(width: number, viewport: number, sidebar: number): number {
  const max = Math.max(RAIL_MIN, Math.min(RAIL_MAX, viewport - sidebar - MAIN_MIN));
  return clamp(width, RAIL_MIN, max);
}

/** 两份宽度一起夹取（窗口 resize 时用）：先按最窄的右栏给左栏算预算，再反过来。 */
export function clampLayout(widths: LayoutWidths, viewport: number): LayoutWidths {
  const sidebar = clamp(
    widths.sidebar,
    SIDEBAR_MIN,
    Math.max(SIDEBAR_MIN, Math.min(SIDEBAR_MAX, viewport - RAIL_MIN - MAIN_MIN)),
  );
  return { sidebar, rail: clampRail(widths.rail, viewport, sidebar) };
}

/** 坏存储逐项回落默认值；非有限数一律不认。 */
export function parseLayout(value: unknown): LayoutWidths {
  if (typeof value !== "object" || value === null) return { ...LAYOUT_DEFAULT };
  const record = value as Record<string, unknown>;
  const pick = (raw: unknown, fallback: number): number =>
    typeof raw === "number" && Number.isFinite(raw) ? raw : fallback;
  return {
    sidebar: pick(record.sidebar, LAYOUT_DEFAULT.sidebar),
    rail: pick(record.rail, LAYOUT_DEFAULT.rail),
  };
}
