import { expect, test } from "vitest";

import {
  DATE_LEVEL_PLANNED_MINUTES,
  elapsedSeconds,
  inspectorProgress,
  isOverEstimate,
  liveLineText,
  normalizeActualMinutes,
  plannedMinutes,
  plannedSeconds,
} from "../../../src/schedule/core/timer-math";
import { strings } from "../../../src/schedule/core/strings";
import type { ActiveTimer, FixtureNode } from "../../../src/schedule/core/types";

function node(patch: Partial<FixtureNode>): FixtureNode {
  return {
    id: "n1",
    projectId: "alpha",
    title: "n1",
    kind: "task",
    status: "planned",
    date: "2026-07-22",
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

const NOW = new Date("2026-08-28T09:00:00.000Z").getTime();

test("plannedSeconds: timed block uses endsAt − startsAt, date-level uses 25 minutes", () => {
  expect(
    plannedSeconds(node({ kind: "time_block", startsAt: "09:00", endsAt: "10:30" })),
  ).toBe(90 * 60);
  expect(plannedSeconds(node({}))).toBe(DATE_LEVEL_PLANNED_MINUTES * 60);
  expect(plannedSeconds(null)).toBe(DATE_LEVEL_PLANNED_MINUTES * 60);
});

test("plannedMinutes: null without a valid timed range", () => {
  expect(plannedMinutes(node({ kind: "time_block", startsAt: "09:00", endsAt: "10:30" }))).toBe(90);
  expect(plannedMinutes(node({}))).toBeNull();
  // Range present but not positive: no planned duration.
  expect(plannedMinutes(node({ kind: "time_block", startsAt: "10:00", endsAt: "10:00" }))).toBeNull();
});

test("normalizeActualMinutes coerces the string|number field", () => {
  expect(normalizeActualMinutes(undefined)).toBe(0);
  expect(normalizeActualMinutes(7)).toBe(7);
  expect(normalizeActualMinutes("12")).toBe(12);
  expect(normalizeActualMinutes("bogus")).toBe(0);
});

test("elapsedSeconds: wall clock while running, frozen while paused", () => {
  expect(elapsedSeconds(timer({}), NOW + 75_000)).toBe(75);
  expect(elapsedSeconds(timer({ elapsedBeforePauseSeconds: 10 }), NOW + 75_000)).toBe(85);
  expect(
    elapsedSeconds(timer({ paused: true, elapsedBeforePauseSeconds: 42 }), NOW + 75_000),
  ).toBe(42);
  // Clock skew never yields negative elapsed.
  expect(elapsedSeconds(timer({}), NOW - 5_000)).toBe(0);
});

test("inspectorProgress: hidden for undated items and date-level items with no actual", () => {
  expect(inspectorProgress(node({ date: "" }), null, NOW)).toBeNull();
  expect(inspectorProgress(node({}), null, NOW)).toBeNull();
  // Undated item with actual minutes still hides (progress is a dated-item line).
  expect(inspectorProgress(node({ date: "", actualMinutes: 5 }), null, NOW)).toBeNull();
});

test("inspectorProgress: timed block shows 计划 even with zero actual", () => {
  expect(
    inspectorProgress(
      node({ kind: "time_block", startsAt: "09:00", endsAt: "10:30" }),
      null,
      NOW,
    ),
  ).toEqual({ actual: 0, planned: 90 });
});

test("inspectorProgress: date-level item with actual uses the 25-minute plan", () => {
  expect(inspectorProgress(node({ actualMinutes: 12 }), null, NOW)).toEqual({
    actual: 12,
    planned: 25,
  });
});

test("inspectorProgress: a running session on the item ticks the actual figure", () => {  // 75 elapsed seconds credit one extra whole minute on top of the stored 2.
  const running = timer({ itemId: "n1" });
  expect(inspectorProgress(node({ actualMinutes: 2 }), running, NOW + 75_000)).toEqual({
    actual: 3,
    planned: 25,
  });
  // A session on a different item does not tick this one.
  const other = timer({ itemId: "n2" });
  expect(inspectorProgress(node({ actualMinutes: 2 }), other, NOW + 75_000)).toEqual({
    actual: 2,
    planned: 25,
  });
  // Paused sessions do not accumulate.
  const paused = timer({ itemId: "n1", paused: true, elapsedBeforePauseSeconds: 30 });
  expect(inspectorProgress(node({ actualMinutes: 2 }), paused, NOW + 600_000)).toEqual({
    actual: 2,
    planned: 25,
  });
});

test("liveLineText: countdown shows 剩, countup 已用, pomodoro 第 N 个番茄", () => {
  const block = node({ kind: "time_block", startsAt: "09:00", endsAt: "10:00" });
  const t = strings.timer;
  expect(liveLineText(timer({ mode: "countdown" }), block, NOW + 60_000, t)).toBe("剩 59:00");
  expect(liveLineText(timer({ mode: "countup" }), block, NOW + 75_000, t)).toBe("已用 01:15");
  expect(liveLineText(timer({ mode: "pomodoro" }), block, NOW, t)).toBe("第 1 个番茄");
  // 25:01 elapsed → break of cycle 1.
  expect(liveLineText(timer({ mode: "pomodoro" }), block, NOW + (25 * 60 + 1) * 1000, t)).toBe(
    "第 1 个番茄 · 休息",
  );
  // 30:01 elapsed → second focus phase.
  expect(liveLineText(timer({ mode: "pomodoro" }), block, NOW + (30 * 60 + 1) * 1000, t)).toBe(
    "第 2 个番茄",
  );
});

test("liveLineText: countdown past zero shows 超时 counting up", () => {
  const block = node({ kind: "time_block", startsAt: "09:00", endsAt: "10:00" });
  expect(
    liveLineText(timer({ mode: "countdown" }), block, NOW + 61 * 60_000, strings.timer),
  ).toBe("超时 01:00");
});


// 006.3: estimatedMinutes display precedence and the over-estimate predicate.
test("inspectorProgress: an estimate shows even with no planned time and zero actual", () => {
  expect(inspectorProgress(node({ estimatedMinutes: 45 }), null, NOW)).toEqual({
    actual: 0,
    planned: 25,
    estimatedMinutes: 45,
  });
  // Undated items still hide the line, estimate or not.
  expect(inspectorProgress(node({ date: "", estimatedMinutes: 45 }), null, NOW)).toBeNull();
});

test("inspectorProgress: estimate rides along with planned time; unset stays undefined", () => {
  const timed = inspectorProgress(
    node({ kind: "time_block", startsAt: "09:00", endsAt: "10:30", estimatedMinutes: 60 }),
    null,
    NOW,
  );
  expect(timed).toEqual({ actual: 0, planned: 90, estimatedMinutes: 60 });
  const noEstimate = inspectorProgress(node({ actualMinutes: 12 }), null, NOW);
  expect(noEstimate).toEqual({ actual: 12, planned: 25 });
  expect(noEstimate?.estimatedMinutes).toBeUndefined();
});

test("isOverEstimate: strict greater-than against the estimate only", () => {
  expect(isOverEstimate(46, 45)).toBe(true);
  expect(isOverEstimate(45, 45)).toBe(false);
  expect(isOverEstimate(44, 45)).toBe(false);
  expect(isOverEstimate(10, 0)).toBe(true);
  // No estimate → never a warning.
  expect(isOverEstimate(999, undefined)).toBe(false);
});
