// 011.4: the timeline's user-controlled ROW RANK.
//
// The row order of the timeline view becomes user-controlled and persisted
// (the human's 2026-10-24 request). The persistence uses ONE optional field
// on the item — `timelineRank` — and that field's value carries the WEEK and
// the POSITION, because the item's own `plainDate` does NOT stand in for the
// rank's week: an item that changes week by another route (an inspector edit)
// must come back UN-RANKED in its new week.
//
// The encoded shape is `<week>#<position>` — the visible week's first day
// (YYYY-MM-DD) and the row's 1-based position inside that week.
//
// Kept in a standalone module (and subpath export) so the browser client
// components can import the codec without pulling the storage layer — the same
// reason `wall-clock.ts` is a module of its own.

/** The separator between the week and the position inside it. */
export const TIMELINE_RANK_SEPARATOR = "#";

/**
 * 011.4: a decoded rank — the week the rank was made in and the row's
 * position inside that week.
 */
export interface TimelineRank {
  /** The visible week's FIRST day (YYYY-MM-DD) — the week the rank names. */
  readonly week: string;
  /** The row's 1-based position inside that week. */
  readonly position: number;
}

/** Encode a rank into the item field's value. */
export function encodeTimelineRank(rank: TimelineRank): string {
  return `${rank.week}${TIMELINE_RANK_SEPARATOR}${rank.position}`;
}

/**
 * Decode a rank. Anything that is not `<week>#<position>` decodes to null —
 * an unranked item, which keeps the derived order.
 */
export function decodeTimelineRank(value: string | null | undefined): TimelineRank | null {
  if (typeof value !== "string" || value.length === 0) return null;
  const at = value.lastIndexOf(TIMELINE_RANK_SEPARATOR);
  if (at <= 0) return null;
  const week = value.slice(0, at);
  const position = Number(value.slice(at + 1));
  if (!/^\d{4}-\d{2}-\d{2}$/.test(week)) return null;
  if (!Number.isInteger(position) || position < 1) return null;
  return { week, position };
}

/** True when `value` is a well-formed rank value. */
export function isTimelineRank(value: unknown): value is string {
  return typeof value === "string" && decodeTimelineRank(value) !== null;
}
