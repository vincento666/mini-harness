import { expect, test } from "vitest";
import { workspaceSchema } from "@schedule-workbench/core";

function baseWorkspace(): Record<string, unknown> {
  return {
    schemaVersion: 1,
    id: "default",
    name: "Schedule Workbench",
    defaultTimeZone: "Asia/Shanghai",
    weekStart: "monday",
    aiWritePolicy: "manual_each",
    version: 1,
    createdAt: "2026-08-01T00:00:00.000Z",
    updatedAt: "2026-08-01T00:00:00.000Z",
  };
}

test("workspaceSchema accepts optional dailyCapacityMinutes and activeTimer", () => {
  const parsed = workspaceSchema.parse({
    ...baseWorkspace(),
    dailyCapacityMinutes: 480,
    activeTimer: {
      itemId: "item-1",
      mode: "pomodoro",
      startedAt: "2026-08-28T10:00:00.000Z",
      elapsedBeforePauseSeconds: 0,
      paused: false,
    },
  });
  expect(parsed.dailyCapacityMinutes).toBe(480);
  expect(parsed.activeTimer).toEqual({
    itemId: "item-1",
    mode: "pomodoro",
    startedAt: "2026-08-28T10:00:00.000Z",
    elapsedBeforePauseSeconds: 0,
    paused: false,
  });
});

test("workspaceSchema still parses a legacy workspace without either field", () => {
  const parsed = workspaceSchema.parse(baseWorkspace());
  expect(parsed.dailyCapacityMinutes).toBeUndefined();
  expect(parsed.activeTimer).toBeUndefined();
  expect(parsed.schemaVersion).toBe(1);
});

test("workspaceSchema rejects a non-positive or non-integer dailyCapacityMinutes", () => {
  for (const bad of [0, -60, 7.5, "480"]) {
    expect(() =>
      workspaceSchema.parse({ ...baseWorkspace(), dailyCapacityMinutes: bad }),
    ).toThrow();
  }
});

test("workspaceSchema rejects malformed activeTimer values", () => {
  const good = {
    itemId: "item-1",
    mode: "countup",
    startedAt: "2026-08-28T10:00:00.000Z",
    elapsedBeforePauseSeconds: 90,
    paused: true,
  };
  expect(() =>
    workspaceSchema.parse({
      ...baseWorkspace(),
      activeTimer: { ...good, mode: "stopwatch" },
    }),
  ).toThrow();
  expect(() =>
    workspaceSchema.parse({
      ...baseWorkspace(),
      activeTimer: { ...good, startedAt: "10:00" },
    }),
  ).toThrow();
  expect(() =>
    workspaceSchema.parse({
      ...baseWorkspace(),
      activeTimer: { ...good, elapsedBeforePauseSeconds: -1 },
    }),
  ).toThrow();
  expect(() =>
    workspaceSchema.parse({
      ...baseWorkspace(),
      activeTimer: { ...good, elapsedBeforePauseSeconds: 1.5 },
    }),
  ).toThrow();
  expect(() =>
    workspaceSchema.parse({
      ...baseWorkspace(),
      activeTimer: { ...good, paused: "yes" },
    }),
  ).toThrow();
});
