/**
 * 009.1: the calendar's week rule and the matrix's data window.
 *
 * `weekStart` is a first-class field of the workspace
 * (`packages/core/src/domain/workspace.ts`), and every view that shows a week
 * must agree on which day the week starts. This module owns that rule — and
 * the `"monday" | "sunday"` type, which was written out in four places while
 * the core schema was the real source.
 *
 * **This module must stay free of runtime relative imports** (type-only is
 * fine): the root Vitest suite imports it with NodeNext resolution while the
 * Next app bundles it, exactly like `timeline-layout.ts`, `table-view.ts` and
 * `capacity.ts`. The day math below is therefore self-contained, and the
 * consistency with `timeline-layout.ts`'s day math is pinned by a unit test in
 * `tests/web/week-start.test.ts` — the same practice the 005.7-repair applied
 * to the duplicated time math. That pin measures this module's own shift
 * against the SHARED `diffIsoDays`: it catches a drift in this module's copy
 * and in the shared difference math. It does NOT catch a drift in the shared
 * `shiftIsoDay` itself — that one is covered by the pre-existing
 * `shiftedSpanEnd` pins in `tests/web/timeline-layout.test.ts` — and a drift
 * that only affects the monday branch is caught by the absolute-date pins and
 * by the weekday pin, not by the consistency pin itself.
 */

/**
 * VH.2.4: the week-start values as a RUNTIME list, so a caller can enumerate
 * the options without casting. `Object.entries` cannot preserve a key type in
 * TypeScript, so enumerating the names map needed an unchecked downcast that
 * asserted the key type without checking it. The union and the list are now
 * ONE fact: this list IS the union, and the union IS this list.
 */
export const WEEK_STARTS = ["monday", "sunday"] as const;

/** The workspace's week start. */
export type WeekStart = (typeof WEEK_STARTS)[number];

/** Shift an ISO day by whole days (plain dates — the day math stays UTC). */
function shiftDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Monday (ISO) of the week containing `iso` (YYYY-MM-DD). UTC day math. */
export function mondayOfWeek(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  const day = d.getUTCDay(); // 0 Sun … 6 Sat
  return shiftDays(iso, -(day === 0 ? 6 : day - 1));
}

/**
 * The first day of the week containing `iso`, honouring the workspace's week
 * start. Monday start → that week's Monday; Sunday start → that week's Sunday
 * (a Sunday is therefore the FIRST day of its own week, not the last).
 */
export function startOfWeek(iso: string, weekStart: WeekStart = "monday"): string {
  if (weekStart === "monday") return mondayOfWeek(iso);
  const d = new Date(`${iso}T00:00:00Z`);
  const day = d.getUTCDay(); // 0 Sun … 6 Sat
  return shiftDays(iso, -day);
}

/**
 * The seven ISO dates of the week containing the anchor, starting on the
 * workspace's week-start day. The columns are the same seven days either
 * way — only their order and their first day change.
 */
export function weekDates(anchorIso: string, weekStart: WeekStart = "monday"): string[] {
  const first = startOfWeek(anchorIso, weekStart);
  return Array.from({ length: 7 }, (_, i) => shiftDays(first, i));
}

/** The matrix renders four weeks of day columns. */
export const MATRIX_RANGE_DAYS = 28;

/**
 * The matrix's data window: 28 days starting at the week-start day of the
 * week containing `today`. The window's LENGTH never changes — only its first
 * day, which is what a workspace's `weekStart` decides.
 */
export function matrixRange(
  todayIso: string,
  weekStart: WeekStart = "monday",
): { rangeStart: string; rangeEnd: string } {
  const rangeStart = startOfWeek(todayIso, weekStart);
  return { rangeStart, rangeEnd: shiftDays(rangeStart, MATRIX_RANGE_DAYS - 1) };
}
