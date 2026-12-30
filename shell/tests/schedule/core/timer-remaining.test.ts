import { expect, test } from "vitest";

import {
  blockEnded,
  plannedSecondsAt,
  sessionStartMs,
  timerProgressFraction,
} from "../../../src/schedule/core/timer-math";
import type { ActiveTimer, FixtureNode } from "../../../src/schedule/core/types";

// 005 UAT R1-2: countdown/pomodoro planned time must take the CURRENT wall
// clock into account — endsAt − max(now, startsAt) for today's blocks.
const TODAY = "2026-07-22";

function node(patch: Partial<FixtureNode>): FixtureNode {
  return {
    id: "n1",
    projectId: "alpha",
    title: "n1",
    kind: "time_block",
    status: "planned",
    date: TODAY,
    startsAt: "09:00",
    endsAt: "11:00",
    ...patch,
  };
}

function timer(patch: Partial<ActiveTimer>): ActiveTimer {
  return {
    itemId: "n1",
    mode: "countdown",
    startedAt: new Date("2026-08-28T09:00:00.000Z").toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
    ...patch,
  };
}

/** Local wall clock at h:m(:s) on an arbitrary day — timezone-agnostic. */
function localNow(h: number, m: number, s = 0): number {
  return new Date(2026, 6, 22, h, m, s).getTime();
}

/** ISO startedAt for a local wall-clock moment (matches localNow above). */
function startedAtLocal(h: number, m: number): string {
  return new Date(localNow(h, m)).toISOString();
}

test("plannedSecondsAt: a mid-block start counts only the remaining part", () => {
  expect(plannedSecondsAt(node({}), localNow(10, 0), TODAY)).toBe(60 * 60);
  expect(plannedSecondsAt(node({}), localNow(10, 30), TODAY)).toBe(30 * 60);
});

test("plannedSecondsAt: starting before the block counts the whole block", () => {
  expect(plannedSecondsAt(node({}), localNow(8, 0), TODAY)).toBe(120 * 60);
  expect(plannedSecondsAt(node({}), localNow(9, 0), TODAY)).toBe(120 * 60);
});

test("plannedSecondsAt: an already-ended block plans zero", () => {
  expect(plannedSecondsAt(node({}), localNow(11, 0), TODAY)).toBe(0);
  expect(plannedSecondsAt(node({}), localNow(12, 30), TODAY)).toBe(0);
  // Past-day blocks are ended; future-day blocks count the whole block.
  expect(plannedSecondsAt(node({ date: "2026-07-21" }), localNow(9, 30), TODAY)).toBe(0);
  expect(plannedSecondsAt(node({ date: "2026-07-23" }), localNow(9, 30), TODAY)).toBe(120 * 60);
});

test("plannedSecondsAt: date-level items and invalid ranges keep the 25-minute default", () => {
  const { startsAt: _s, endsAt: _e, ...dateLevel } = node({});
  expect(plannedSecondsAt(dateLevel, localNow(10, 0), TODAY)).toBe(25 * 60);
  expect(plannedSecondsAt(null, localNow(10, 0), TODAY)).toBe(25 * 60);
  expect(plannedSecondsAt(node({ startsAt: "11:00", endsAt: "09:00" }), localNow(10, 0), TODAY)).toBe(
    25 * 60,
  );
});

test("blockEnded: today's block whose end passed, or any past-day block", () => {
  expect(blockEnded(node({}), localNow(11, 0), TODAY)).toBe(true);
  expect(blockEnded(node({}), localNow(10, 59), TODAY)).toBe(false);
  expect(blockEnded(node({ date: "2026-07-21" }), localNow(9, 0), TODAY)).toBe(true);
  expect(blockEnded(node({ date: "2026-07-23" }), localNow(12, 0), TODAY)).toBe(false);
  // Date-level items are never "ended" (no end time exists).
  const { startsAt: _s, endsAt: _e, ...dateLevel } = node({});
  expect(blockEnded(dateLevel, localNow(23, 0), TODAY)).toBe(false);
});

test("sessionStartMs: startedAt minus the pre-pause credit", () => {
  const start = new Date("2026-08-28T09:00:00.000Z").getTime();
  expect(sessionStartMs(timer({}))).toBe(start);
  expect(sessionStartMs(timer({ elapsedBeforePauseSeconds: 90 }))).toBe(start - 90_000);
});

test("timerProgressFraction: countup has no total and no bar", () => {
  expect(
    timerProgressFraction(timer({ mode: "countup" }), node({}), localNow(10, 0), TODAY),
  ).toBeNull();
});

test("timerProgressFraction: countdown fills elapsed/planned and clamps full in overtime", () => {
  const t = timer({ startedAt: startedAtLocal(10, 0) });
  // Mid-block start (10:00 on 09:00–11:00): planned 60 min, 15 elapsed → 25%.
  expect(timerProgressFraction(t, node({}), localNow(10, 15), TODAY)).toBeCloseTo(0.25);
  expect(timerProgressFraction(t, node({}), localNow(10, 0), TODAY)).toBe(0);
  // Overtime past endsAt: clamped full.
  expect(timerProgressFraction(t, node({}), localNow(11, 5), TODAY)).toBe(1);
});

test("timerProgressFraction: pomodoro tracks progress within each 25/5 phase", () => {
  const t = timer({ mode: "pomodoro", startedAt: startedAtLocal(9, 0) });
  // Halfway through the first 25-minute focus phase.
  expect(timerProgressFraction(t, node({}), localNow(9, 12, 30), TODAY)).toBeCloseTo(0.5);
  // Halfway through the 5-minute rest phase (the bar resets per phase).
  expect(timerProgressFraction(t, node({}), localNow(9, 27, 30), TODAY)).toBeCloseTo(0.5);
  // Block overtime (past 11:00) clamps full.
  expect(timerProgressFraction(t, node({}), localNow(11, 1), TODAY)).toBe(1);
});
