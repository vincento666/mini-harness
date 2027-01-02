import { expect, test } from "vitest";
import { itemInputSchema, itemSchema } from "@schedule-workbench/core";

// 006.3: mirrors item-actual-minutes.test.ts (005.1 optional-field pattern).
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

test("itemInputSchema and itemSchema accept an optional estimatedMinutes", () => {
  const input = itemInputSchema.parse({ ...baseItem(), estimatedMinutes: 45 });
  expect(input.estimatedMinutes).toBe(45);

  const stored = itemSchema.parse({ ...storedItem(), estimatedMinutes: 0 });
  expect(stored.estimatedMinutes).toBe(0);
  expect(stored.schemaVersion).toBe(1);
});

test("legacy items without estimatedMinutes parse unchanged", () => {
  const input = itemInputSchema.parse(baseItem());
  expect(input.estimatedMinutes).toBeUndefined();

  const stored = itemSchema.parse(storedItem());
  expect(stored.estimatedMinutes).toBeUndefined();
  expect(stored.schemaVersion).toBe(1);
});

test("item schemas reject negative or non-integer estimatedMinutes", () => {
  for (const bad of [-1, 1.5, "45"]) {
    expect(() =>
      itemInputSchema.parse({ ...baseItem(), estimatedMinutes: bad }),
    ).toThrow();
    expect(() =>
      itemSchema.parse({ ...storedItem(), estimatedMinutes: bad }),
    ).toThrow();
  }
});
