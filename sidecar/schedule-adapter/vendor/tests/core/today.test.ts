import { expect, test } from "vitest";
import { todayInTimeZone } from "@schedule-workbench/core";

test("todayInTimeZone resolves the local calendar day for the given IANA time zone", () => {
  const now = new Date("2026-08-01T16:30:00.000Z");
  expect(todayInTimeZone(now, "Asia/Shanghai")).toBe("2026-08-02");
  expect(todayInTimeZone(now, "America/Los_Angeles")).toBe("2026-08-01");
});
