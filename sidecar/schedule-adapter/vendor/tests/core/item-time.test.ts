import { expect, test } from "vitest";
import { itemInputSchema, itemSchema } from "@schedule-workbench/core";

function baseItem(): Record<string, unknown> {
  return {
    id: "item-1",
    projectId: "proj-1",
    title: "录播剪辑",
    kind: "time_block",
    plainDate: "2026-08-02",
  };
}

test("itemInputSchema accepts a time_block with an HH:mm range and a stageId", () => {
  const parsed = itemInputSchema.parse({
    ...baseItem(),
    startsAt: "09:00",
    endsAt: "10:30",
    stageId: "draft",
  });
  expect(parsed.startsAt).toBe("09:00");
  expect(parsed.endsAt).toBe("10:30");
  expect(parsed.stageId).toBe("draft");
});

test("itemInputSchema rejects a time range missing one end", () => {
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), startsAt: "09:00" }),
  ).toThrow();
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), endsAt: "10:30" }),
  ).toThrow();
});

test("itemInputSchema rejects a time range on non-time_block kinds", () => {
  for (const kind of ["milestone", "task"]) {
    expect(() =>
      itemInputSchema.parse({
        ...baseItem(),
        kind,
        startsAt: "09:00",
        endsAt: "10:30",
      }),
    ).toThrow();
  }
});

test("itemInputSchema rejects endsAt not after startsAt", () => {
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), startsAt: "09:00", endsAt: "09:00" }),
  ).toThrow();
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), startsAt: "23:30", endsAt: "00:15" }),
  ).toThrow();
});

test("itemInputSchema accepts endsAt 24:00 as the day boundary", () => {
  const late = itemInputSchema.parse({
    ...baseItem(),
    startsAt: "23:30",
    endsAt: "24:00",
  });
  expect(late.endsAt).toBe("24:00");
  const wholeDay = itemInputSchema.parse({
    ...baseItem(),
    startsAt: "00:00",
    endsAt: "24:00",
  });
  expect(wholeDay.endsAt).toBe("24:00");
});

test("itemInputSchema rejects 24:00 as startsAt (boundary is end-only)", () => {
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), startsAt: "24:00", endsAt: "24:00" }),
  ).toThrow();
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), startsAt: "24:00", endsAt: "23:00" }),
  ).toThrow();
});

test("itemInputSchema rejects malformed HH:mm values", () => {
  // "24:00" is well-formed now (day boundary for endsAt); its startsAt
  // rejection is covered by the dedicated end-only test above.
  for (const bad of ["9:00", "24:01", "09:60", "2026-08-02T09:00:00.000Z"]) {
    expect(() =>
      itemInputSchema.parse({ ...baseItem(), startsAt: bad, endsAt: "10:30" }),
    ).toThrow();
  }
});

test("itemSchema validates the same time-range rules on stored items", () => {
  const stored = {
    ...baseItem(),
    schemaVersion: 1,
    status: "planned",
    version: 1,
    createdAt: "2026-08-01T00:00:00.000Z",
    updatedAt: "2026-08-01T00:00:00.000Z",
  };
  expect(() =>
    itemSchema.parse({ ...stored, startsAt: "09:00", endsAt: "08:00" }),
  ).toThrow();
  expect(() =>
    itemSchema.parse({ ...stored, startsAt: "24:00", endsAt: "24:00" }),
  ).toThrow();
  const late = itemSchema.parse({ ...stored, startsAt: "22:30", endsAt: "24:00" });
  expect(late.endsAt).toBe("24:00");
});
