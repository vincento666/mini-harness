import type { FixtureNode } from "./types.js";

/**
 * 006.4b month view: same-slot row grouping (pure logic, unit-tested in
 * tests/web/month-slots.test.ts).
 *
 * This module is imported by the root vitest suite (NodeNext resolution) and
 * by the Next app (bundler resolution): like table-view.ts/timer-math.ts it
 * must stay free of runtime relative imports (type-only is fine).
 */

/** Timed blocks first (sorted by startsAt), then date-level nodes in arrival order. */
export function sortMonthNodes(nodes: FixtureNode[]): FixtureNode[] {
  return [...nodes].sort((a, b) => {
    if (a.startsAt && b.startsAt) return a.startsAt.localeCompare(b.startsAt);
    if (a.startsAt) return -1;
    if (b.startsAt) return 1;
    return 0;
  });
}

/** Identity of a node's time slot; null for date-level nodes. */
function slotKey(n: FixtureNode): string | null {
  return n.startsAt && n.endsAt ? `${n.startsAt}–${n.endsAt}` : null;
}

/**
 * Group sorted day nodes by identical time slot (same startsAt AND endsAt);
 * date-level nodes form their own trailing group. Consecutive grouping only
 * merges adjacent equal slots — two equal slots separated by a different
 * endsAt render as two same-time rows (cosmetic edge case, data-safe).
 */
export function groupMonthSlots(sorted: FixtureNode[]): FixtureNode[][] {
  const groups: FixtureNode[][] = [];
  for (const node of sorted) {
    const key = slotKey(node);
    const last = groups[groups.length - 1];
    if (key !== null && last && slotKey(last[0]!) === key) {
      last.push(node);
    } else if (key === null && last && slotKey(last[0]!) === null) {
      last.push(node);
    } else {
      groups.push([node]);
    }
  }
  return groups;
}

/**
 * In-cell rows (006.4b): same-slot timed blocks (identical startsAt AND
 * endsAt) share one side-by-side row; every other node — including every
 * date-level item — keeps its own row, so the date-level trailing stack is
 * unchanged. Same consecutive-grouping caveat as groupMonthSlots.
 */
export function groupMonthCellRows(sorted: FixtureNode[]): FixtureNode[][] {
  const rows: FixtureNode[][] = [];
  for (const node of sorted) {
    const key = slotKey(node);
    const last = rows[rows.length - 1];
    if (key !== null && last && slotKey(last[0]!) === key) {
      last.push(node);
    } else {
      rows.push([node]);
    }
  }
  return rows;
}
