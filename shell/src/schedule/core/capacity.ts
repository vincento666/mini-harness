import type { FixtureNode } from "./types.js";

// This module is imported by the root vitest suite (NodeNext resolution) and
// by the Next app (bundler resolution): like timer-math.ts it must stay free
// of runtime relative imports. timeToMinutes therefore mirrors the canonical
// one in ../components/week-agenda-layout.ts — keep them in sync
// ("24:00" → 1440); tests/web/time-to-minutes.test.ts pins all three copies
// to the same values.
export function timeToMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(":").map(Number);
  return h! * 60 + m!;
}

/**
 * Client-side fallback when workspace.dailyCapacityMinutes is unset (005.1).
 * Mirror of the canonical DEFAULT_DAILY_CAPACITY_MINUTES in
 * @schedule-workbench/core (domain/workspace.ts): this module is dual-imported
 * by the root vitest suite (NodeNext resolution) and the Next app (bundler
 * resolution), so it cannot runtime-import the core package. The consistency
 * test in tests/web/capacity.test.ts pins the two copies equal.
 */
export const DEFAULT_DAILY_CAPACITY_MINUTES = 480;

/**
 * Per-day scheduled minutes: the sum of (endsAt − startsAt) over each day's
 * timed time_blocks. Date-level items (untimed blocks, tasks, milestones) and
 * undated inbox items never count.
 */
export function scheduledMinutesByDate(nodes: FixtureNode[]): Map<string, number> {
  const sums = new Map<string, number>();
  for (const node of nodes) {
    if (!node.date || node.kind !== "time_block" || !node.startsAt || !node.endsAt) {
      continue;
    }
    const minutes = timeToMinutes(node.endsAt) - timeToMinutes(node.startsAt);
    if (minutes <= 0) continue;
    sums.set(node.date, (sums.get(node.date) ?? 0) + minutes);
  }
  return sums;
}

/**
 * Dates whose scheduled minutes exceed the capacity — STRICTLY greater: a day
 * exactly at the threshold never warns. Value = that day's scheduled minutes
 * (for the tooltip).
 */
export function overCapacityByDate(
  nodes: FixtureNode[],
  capacityMinutes: number,
): Map<string, number> {
  const over = new Map<string, number>();
  for (const [date, minutes] of scheduledMinutesByDate(nodes)) {
    if (minutes > capacityMinutes) over.set(date, minutes);
  }
  return over;
}
