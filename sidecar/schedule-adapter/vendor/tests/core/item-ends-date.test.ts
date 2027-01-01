import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  ensureWorkspaceDirectories,
  getItem,
  itemInputSchema,
  itemSchema,
  putItem,
  workspaceSchema,
  writeJsonAtomic,
} from "@schedule-workbench/core";

// 007.1: mirrors item-estimated-minutes.test.ts (006.3 optional-field pattern).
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

test("itemInputSchema and itemSchema accept an optional endsDate on task and milestone", () => {
  for (const kind of ["task", "milestone"]) {
    const input = itemInputSchema.parse({ ...baseItem(), kind, endsDate: "2026-08-05" });
    expect(input.endsDate).toBe("2026-08-05");

    const stored = itemSchema.parse({ ...storedItem(), kind, endsDate: "2026-08-05" });
    expect(stored.endsDate).toBe("2026-08-05");
    expect(stored.schemaVersion).toBe(1);
  }
});

test("legacy items without endsDate parse unchanged", () => {
  const input = itemInputSchema.parse(baseItem());
  expect(input.endsDate).toBeUndefined();

  const stored = itemSchema.parse(storedItem());
  expect(stored.endsDate).toBeUndefined();
  expect(stored.schemaVersion).toBe(1);
});

test("item schemas reject endsDate on time_block", () => {
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), kind: "time_block", endsDate: "2026-08-05" }),
  ).toThrow();
  expect(() =>
    itemSchema.parse({ ...storedItem(), kind: "time_block", endsDate: "2026-08-05" }),
  ).toThrow();
});

test("item schemas reject endsDate before plainDate", () => {
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), endsDate: "2026-08-01" }),
  ).toThrow();
  expect(() =>
    itemSchema.parse({ ...storedItem(), endsDate: "2026-08-01" }),
  ).toThrow();
});

test("item schemas reject endsDate without plainDate", () => {
  const { plainDate: _drop, ...undated } = baseItem();
  expect(() => itemInputSchema.parse({ ...undated, endsDate: "2026-08-05" })).toThrow();
  const { plainDate: _dropStored, ...undatedStored } = storedItem();
  expect(() => itemSchema.parse({ ...undatedStored, endsDate: "2026-08-05" })).toThrow();
});

test("endsDate equal to plainDate is a legal single-day value, kept as-is", () => {
  const input = itemInputSchema.parse({ ...baseItem(), endsDate: "2026-08-02" });
  expect(input.endsDate).toBe("2026-08-02");
  const stored = itemSchema.parse({ ...storedItem(), endsDate: "2026-08-02" });
  expect(stored.endsDate).toBe("2026-08-02");
});

test("item schemas reject malformed endsDate values", () => {
  for (const bad of ["2026-8-5", "08/05/2026", "2026-08-05T00:00:00.000Z", 123]) {
    expect(() => itemInputSchema.parse({ ...baseItem(), endsDate: bad })).toThrow();
    expect(() => itemSchema.parse({ ...storedItem(), endsDate: bad })).toThrow();
  }
});

test("a timed multi-day span carries startsAt/endsAt on task and milestone", () => {
  for (const kind of ["task", "milestone"]) {
    const parsed = itemInputSchema.parse({
      ...baseItem(),
      kind,
      endsDate: "2026-08-05",
      startsAt: "09:00",
      endsAt: "17:30",
    });
    expect(parsed.startsAt).toBe("09:00");
    expect(parsed.endsAt).toBe("17:30");
  }
});

test("a timed multi-day span still requires both times (both-or-neither)", () => {
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), endsDate: "2026-08-05", startsAt: "09:00" }),
  ).toThrow();
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), endsDate: "2026-08-05", endsAt: "17:30" }),
  ).toThrow();
});

test("a multi-day span without times is a valid date-level span", () => {
  const parsed = itemInputSchema.parse({ ...baseItem(), endsDate: "2026-08-05" });
  expect(parsed.startsAt).toBeUndefined();
  expect(parsed.endsAt).toBeUndefined();
});

test("a timed span's last-day end may be before its first-day start (cross-day)", () => {
  const parsed = itemInputSchema.parse({
    ...baseItem(),
    endsDate: "2026-08-05",
    startsAt: "17:00",
    endsAt: "09:00",
  });
  expect(parsed.endsAt).toBe("09:00");
  // 24:00 stays end-only, also on spans.
  expect(() =>
    itemInputSchema.parse({
      ...baseItem(),
      endsDate: "2026-08-05",
      startsAt: "24:00",
      endsAt: "09:00",
    }),
  ).toThrow();
});

test("startsAt/endsAt stay time_block-only without a multi-day endsDate", () => {
  // Same-day endsDate (== plainDate) does not unlock times on a task.
  expect(() =>
    itemInputSchema.parse({
      ...baseItem(),
      endsDate: "2026-08-02",
      startsAt: "09:00",
      endsAt: "10:00",
    }),
  ).toThrow();
  expect(() =>
    itemInputSchema.parse({ ...baseItem(), startsAt: "09:00", endsAt: "10:00" }),
  ).toThrow();
});

// Service-surface pin: putItem is the single write path and spreads the whole
// input, so endsDate must round-trip through create and overwrite untouched.
test("putItem persists endsDate and getItem reads it back", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-endsdate-"));
  await ensureWorkspaceDirectories(root);
  const timestamp = new Date().toISOString();
  await writeJsonAtomic(
    join(root, "workspace.json"),
    workspaceSchema.parse({
      schemaVersion: 1,
      id: "default",
      name: "Test Workspace",
      defaultTimeZone: "UTC",
      weekStart: "monday",
      aiWritePolicy: "manual_each",
      version: 1,
      createdAt: timestamp,
      updatedAt: timestamp,
    }),
  );

  const created = await putItem(root, "human", {
    ...baseItem(),
    endsDate: "2026-08-05",
  });
  if (created.status !== "applied") {
    throw new Error("expected human put to apply directly");
  }
  expect(created.record.endsDate).toBe("2026-08-05");
  expect((await getItem(root, "item-1"))?.endsDate).toBe("2026-08-05");

  // The schema rejects an invalid span at the service boundary too.
  await expect(
    putItem(root, "human", { ...baseItem(), endsDate: "2026-08-01" }),
  ).rejects.toThrow();
});
