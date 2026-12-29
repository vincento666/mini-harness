import { expect, test } from "vitest";

import {
  addDays,
  addMonths,
  monthGridWeeks,
  todayIso,
} from "../../../src/schedule/core/month-grid";

test("monthGridWeeks returns Monday-start weeks covering the whole month", () => {
  // 2026-07-01 is a Wednesday, so the grid leads with Monday 2026-06-29.
  const weeks = monthGridWeeks(2026, 7);
  expect(weeks[0]?.[0]).toBe("2026-06-29");
  const flat = weeks.flat();
  expect(flat.length % 7).toBe(0);
  expect(flat).toContain("2026-07-01");
  expect(flat).toContain("2026-07-31");
  // Cells are consecutive days, so arrow-key ±1/±7 stay inside the grid math.
  for (let i = 1; i < flat.length; i += 1) {
    expect(flat[i]).toBe(addDays(flat[0] ?? "", i));
  }
});

test("monthGridWeeks keeps every week Monday-start with 7 days across boundaries", () => {
  for (const [year, month] of [
    [2026, 2],
    [2026, 12],
    [2027, 1],
  ] as const) {
    const weeks = monthGridWeeks(year, month);
    for (const week of weeks) {
      expect(week).toHaveLength(7);
      expect(new Date(`${week[0] ?? ""}T00:00:00Z`).getUTCDay()).toBe(1);
    }
    const flat = weeks.flat();
    const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
    const mm = String(month).padStart(2, "0");
    expect(flat).toContain(`${year}-${mm}-01`);
    expect(flat).toContain(`${year}-${mm}-${String(lastDay).padStart(2, "0")}`);
  }
});

test("addDays crosses month and year boundaries in UTC", () => {
  expect(addDays("2026-07-31", 1)).toBe("2026-08-01");
  expect(addDays("2026-07-01", -1)).toBe("2026-06-30");
  expect(addDays("2026-01-01", -1)).toBe("2025-12-31");
  expect(addDays("2026-07-22", 0)).toBe("2026-07-22");
});

test("addMonths clamps the day to the target month length", () => {
  expect(addMonths("2026-01-31", 1)).toBe("2026-02-28");
  expect(addMonths("2026-07-22", -1)).toBe("2026-06-22");
  expect(addMonths("2026-12-15", 1)).toBe("2027-01-15");
  expect(addMonths("2026-01-15", -13)).toBe("2024-12-15");
});

test("todayIso returns a YYYY-MM-DD plain date", () => {
  expect(todayIso()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
});
