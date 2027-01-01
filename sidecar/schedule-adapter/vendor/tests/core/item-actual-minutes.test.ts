import { expect, test } from "vitest";
import { itemInputSchema, itemSchema } from "@schedule-workbench/core";

function baseItem(): Record<string, unknown> {
  return {
    id: "item-1",
    projectId: null,
    title: "录播剪辑",
    kind: "task",
    plainDate: "2026-08-02",
  };
}

function storedItem(): Record<string, unknown> {
  return {
    ...baseItem(),
    schemaVersion: 1,
    status: "planned",
    version: 1,
    createdAt: "2026-08-01T00:00:00.000Z",
    updatedAt: "2026-08-01T00:00:00.000Z",
  };
}

test("itemInputSchema and itemSchema accept an optional actualMinutes", () => {
  const input = itemInputSchema.parse({ ...baseItem(), actualMinutes: 45 });
  expect(input.actualMinutes).toBe(45);

  const stored = itemSchema.parse({ ...storedItem(), actualMinutes: 0 });
  expect(stored.actualMinutes).toBe(0);
  expect(stored.schemaVersion).toBe(1);
});

test("legacy items without actualMinutes parse unchanged", () => {
  const input = itemInputSchema.parse(baseItem());
  expect(input.actualMinutes).toBeUndefined();

  const stored = itemSchema.parse(storedItem());
  expect(stored.actualMinutes).toBeUndefined();
  expect(stored.schemaVersion).toBe(1);
});

test("item schemas reject negative or non-integer actualMinutes", () => {
  for (const bad of [-1, 1.5, "45"]) {
    expect(() =>
      itemInputSchema.parse({ ...baseItem(), actualMinutes: bad }),
    ).toThrow();
    expect(() =>
      itemSchema.parse({ ...storedItem(), actualMinutes: bad }),
    ).toThrow();
  }
});
