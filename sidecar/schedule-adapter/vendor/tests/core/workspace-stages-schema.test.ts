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

test("workspaceSchema keeps an optional stages list when present", () => {
  const parsed = workspaceSchema.parse({
    ...baseWorkspace(),
    stages: [{ id: "draft", title: "草稿", colorToken: "red" }],
  });
  expect(parsed.stages).toEqual([
    { id: "draft", title: "草稿", colorToken: "red" },
  ]);
});

test("workspaceSchema still parses a legacy workspace without stages", () => {
  const parsed = workspaceSchema.parse(baseWorkspace());
  expect(parsed.stages).toBeUndefined();
});

test("workspaceSchema rejects a stage color outside the 8-token palette", () => {
  expect(() =>
    workspaceSchema.parse({
      ...baseWorkspace(),
      stages: [{ id: "draft", title: "草稿", colorToken: "crimson" }],
    }),
  ).toThrow();
});
