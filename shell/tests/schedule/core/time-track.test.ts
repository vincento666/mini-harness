import { expect, test } from "vitest";

import {
  TRACK_MAX,
  clampEnd,
  clampStart,
  snapToStep,
  toClock,
  toMinutes,
} from "../../../src/schedule/core/time-track";

test("toMinutes/toClock round-trip including the 24:00 day boundary", () => {
  expect(toMinutes("00:00")).toBe(0);
  expect(toMinutes("09:30")).toBe(570);
  expect(toMinutes("23:59")).toBe(1439);
  expect(toMinutes("24:00")).toBe(1440);
  expect(toClock(0)).toBe("00:00");
  expect(toClock(570)).toBe("09:30");
  expect(toClock(1439)).toBe("23:59");
  expect(toClock(1440)).toBe("24:00");
  expect(TRACK_MAX).toBe(1440);
});

test("snapToStep snaps to the nearest 15 minutes", () => {
  expect(snapToStep(0)).toBe(0);
  expect(snapToStep(7)).toBe(0);
  expect(snapToStep(8)).toBe(15);
  expect(snapToStep(67)).toBe(60);
  expect(snapToStep(68)).toBe(75);
  expect(snapToStep(1439)).toBe(1440);
});

test("clampStart keeps start ≥ 00:00 and at least 15 minutes before the end", () => {
  expect(clampStart(-5, 600)).toBe(0);
  expect(clampStart(0, 600)).toBe(0);
  expect(clampStart(570, 600)).toBe(570);
  // The handle stops 15 minutes short of the other handle.
  expect(clampStart(595, 600)).toBe(585);
  expect(clampStart(1200, 600)).toBe(585);
  // No end set: start may reach 23:45 but never the 24:00 boundary.
  expect(clampStart(1439, null)).toBe(1425);
  expect(clampStart(1440, null)).toBe(1425);
});

test("clampEnd keeps end at least 15 minutes after start and ≤ 24:00", () => {
  expect(clampEnd(0, 600)).toBe(615);
  expect(clampEnd(600, 600)).toBe(615);
  expect(clampEnd(720, 600)).toBe(720);
  // The end handle may reach the 24:00 day boundary but not past it.
  expect(clampEnd(1440, 600)).toBe(1440);
  expect(clampEnd(1500, 600)).toBe(1440);
});
