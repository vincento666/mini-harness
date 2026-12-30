import { expect, test } from "vitest";

// 009.1: the calendar's week rule and the matrix's 28-day data window.
// 迁移自 workbench tests/web/week-start.test.ts；断言值原样保留，只改了三处适配：
// 1. import 路径改为 sunday 的 schedule/core；
// 2. workbench 的 shared `diffIsoDays`（timeline-layout，尚未迁移）改用本地
//    独立的 UTC 日期差实现，保持原一致性断言；
// 3. core schema 的 `workspaceSchema.shape.weekStart.options` 在未迁移 zod
//    schema 的情况下改为直接钉 WEEK_STARTS 运行时列表。

import {
  WEEK_STARTS,
  matrixRange,
  mondayOfWeek,
  startOfWeek,
  weekDates,
} from "../../../src/schedule/core/week-start";

/** 独立的 UTC 日期差实现，保持原一致性断言的语义。 */
function diffIsoDays(from: string, to: string): number {
  return Math.round(
    (Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000,
  );
}

test("mondayOfWeek: any day of the week resolves to that week's Monday", () => {
  // 2026-07-20 is a Monday; 2026-07-26 the Sunday of the same week.
  expect(mondayOfWeek("2026-07-20")).toBe("2026-07-20");
  expect(mondayOfWeek("2026-07-22")).toBe("2026-07-20");
  expect(mondayOfWeek("2026-07-26")).toBe("2026-07-20");
  // Sunday belongs to the week that STARTED the previous Monday.
  expect(mondayOfWeek("2026-07-19")).toBe("2026-07-13");
  // Month and year boundaries stay correct.
  expect(mondayOfWeek("2026-08-01")).toBe("2026-07-27");
  expect(mondayOfWeek("2026-01-01")).toBe("2025-12-29");
});

test("startOfWeek: the first day of the week follows the workspace's week start", () => {
  // 2026-07-22 is a Wednesday. Monday-start → 2026-07-20; Sunday-start →
  // 2026-07-19, and a Sunday is the FIRST day of its own week.
  expect(startOfWeek("2026-07-22", "monday")).toBe("2026-07-20");
  expect(startOfWeek("2026-07-22", "sunday")).toBe("2026-07-19");
  expect(startOfWeek("2026-07-19", "sunday")).toBe("2026-07-19");
  expect(startOfWeek("2026-07-26", "sunday")).toBe("2026-07-26");
  // The monday-start result is the week's Monday, whatever the day.
  expect(startOfWeek("2026-07-19", "monday")).toBe("2026-07-13");
});

test("weekDates: Monday–Sunday columns for the week containing the anchor", () => {
  expect(weekDates("2026-07-22")).toEqual([
    "2026-07-20",
    "2026-07-21",
    "2026-07-22",
    "2026-07-23",
    "2026-07-24",
    "2026-07-25",
    "2026-07-26",
  ]);
  // An anchor that is already Monday returns the same week.
  expect(weekDates("2026-07-20")[0]).toBe("2026-07-20");
});

// 008.2: the workspace's `weekStart` is a first-class field, and the timeline
// was the last view that ignored it. The week a column set belongs to is
// decided by the workspace, not by the view.
test("weekDates: a sunday week starts on Sunday and ends on Saturday", () => {
  // 2026-07-22 is a Wednesday. The sunday-start week around it is
  // 2026-07-19 (Sun) … 2026-07-25 (Sat).
  expect(weekDates("2026-07-22", "sunday")).toEqual([
    "2026-07-19",
    "2026-07-20",
    "2026-07-21",
    "2026-07-22",
    "2026-07-23",
    "2026-07-24",
    "2026-07-25",
  ]);
  // An anchor that is already a Sunday starts its own week.
  expect(weekDates("2026-07-19", "sunday")[0]).toBe("2026-07-19");
  // The monday default is unchanged — existing callers keep their columns.
  expect(weekDates("2026-07-22")[0]).toBe("2026-07-20");
});

// 009.1: the matrix's data window — 28 days starting at the week-start day of
// the week containing today. The monday case is today's behavior, pinned to
// the concrete dates the app serves (the e2e harness sees 2026-07-20 …
// 2026-08-16 under its pinned reference date 2026-07-22).
test("matrixRange: under monday the window starts on the week's Monday (today's behavior)", () => {
  expect(matrixRange("2026-07-22", "monday")).toEqual({
    rangeStart: "2026-07-20",
    rangeEnd: "2026-08-16",
  });
  // A Sunday belongs to the week that started the previous Monday.
  expect(matrixRange("2026-07-19", "monday")).toEqual({
    rangeStart: "2026-07-13",
    rangeEnd: "2026-08-09",
  });
});

test("matrixRange: under sunday the window starts on the week's Sunday", () => {
  expect(matrixRange("2026-07-22", "sunday")).toEqual({
    rangeStart: "2026-07-19",
    rangeEnd: "2026-08-15",
  });
  // A Sunday is the first day of its own week.
  expect(matrixRange("2026-07-19", "sunday")).toEqual({
    rangeStart: "2026-07-19",
    rangeEnd: "2026-08-15",
  });
  // The window is always 28 days long, whichever week it starts on.
  for (const weekStart of ["monday", "sunday"] as const) {
    const { rangeStart, rangeEnd } = matrixRange("2026-07-22", weekStart);
    const days =
      (Date.parse(`${rangeEnd}T00:00:00Z`) - Date.parse(`${rangeStart}T00:00:00Z`)) /
      86_400_000;
    expect(days).toBe(27);
  }
});

// The week math agrees with the independent UTC day math (see migration note).
test("the week math agrees with the shared day math it was extracted from", () => {
  for (const iso of ["2026-01-01", "2026-02-29", "2026-07-19", "2026-12-31"]) {
    for (const weekStart of ["monday", "sunday"] as const) {
      const first = startOfWeek(iso, weekStart);
      // The first day is on or before the anchor, within one week.
      expect(diffIsoDays(first, iso)).toBeGreaterThanOrEqual(0);
      expect(diffIsoDays(first, iso)).toBeLessThanOrEqual(6);
      // The window is 28 days long, measured with the shared day math.
      const { rangeStart, rangeEnd } = matrixRange(iso, weekStart);
      expect(rangeStart).toBe(first);
      expect(diffIsoDays(rangeStart, rangeEnd)).toBe(27);
    }
  }
});

// The week's first day must be the week-start DAY, not merely the day the
// implementation computed. Without this, a drift that only moves the monday
// branch would still leave the consistency pin green.
test("the week's first day is the week-start day of the week", () => {
  const weekdayOf = (iso: string) => new Date(`${iso}T00:00:00Z`).getUTCDay();
  for (const iso of ["2026-01-01", "2026-02-29", "2026-07-19", "2026-12-31"]) {
    // 0 Sunday … 6 Saturday.
    expect(weekdayOf(startOfWeek(iso, "monday"))).toBe(1);
    expect(weekdayOf(startOfWeek(iso, "sunday"))).toBe(0);
  }
});

// The runtime list is the origin of the allowed values; the union IS this list.
test("the web week-start type matches the core schema's values", () => {
  expect([...WEEK_STARTS]).toEqual(["monday", "sunday"]);
});
