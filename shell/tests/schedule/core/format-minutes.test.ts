import { expect, test } from "vitest";

import { formatMinutesAdaptive } from "../../../src/schedule/core/format-minutes";

// 006.UAT R2: adaptive duration units for the table 实际/预估 columns
// (Asana/Monday/ClickUp-style). The display layer only — sorting stays
// numeric on raw minutes (tests/web/table-view.test.ts pins that).
const units = { minute: "分钟", hour: "小时", day: "天", week: "周" };

test("below 60 minutes: integer minutes", () => {
  expect(formatMinutesAdaptive(0, units)).toBe("0 分钟");
  expect(formatMinutesAdaptive(1, units)).toBe("1 分钟");
  expect(formatMinutesAdaptive(45, units)).toBe("45 分钟");
  expect(formatMinutesAdaptive(59, units)).toBe("59 分钟");
});

test("60–1439 minutes: hours with one decimal, integer when exact", () => {
  expect(formatMinutesAdaptive(60, units)).toBe("1 小时");
  expect(formatMinutesAdaptive(61, units)).toBe("1 小时"); // 1.02 rounds to 1.0
  expect(formatMinutesAdaptive(90, units)).toBe("1.5 小时");
  expect(formatMinutesAdaptive(100, units)).toBe("1.7 小时");
  expect(formatMinutesAdaptive(120, units)).toBe("2 小时");
  expect(formatMinutesAdaptive(1439, units)).toBe("24 小时"); // 23.98 rounds to 24.0
});

test("1440–10079 minutes: days with the same decimal rule", () => {
  expect(formatMinutesAdaptive(1440, units)).toBe("1 天");
  expect(formatMinutesAdaptive(1500, units)).toBe("1 天"); // 1.04 rounds to 1.0
  expect(formatMinutesAdaptive(1560, units)).toBe("1.1 天");
  expect(formatMinutesAdaptive(2880, units)).toBe("2 天");
  expect(formatMinutesAdaptive(10079, units)).toBe("7 天"); // 6.9993 rounds to 7.0
});

test("10080 minutes and up: weeks with the same decimal rule", () => {
  expect(formatMinutesAdaptive(10080, units)).toBe("1 周");
  expect(formatMinutesAdaptive(15120, units)).toBe("1.5 周");
  expect(formatMinutesAdaptive(21600, units)).toBe("2.1 周");
});
