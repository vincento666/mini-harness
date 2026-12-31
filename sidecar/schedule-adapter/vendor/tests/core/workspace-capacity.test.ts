import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  ensureWorkspaceDirectories,
  getDailyCapacityMinutes,
  readJson,
  setDailyCapacityMinutes,
  workspaceSchema,
  writeJsonAtomic,
  type Workspace,
} from "@schedule-workbench/core";

async function initWorkspace(root: string): Promise<Workspace> {
  await ensureWorkspaceDirectories(root);
  const timestamp = new Date().toISOString();
  const workspace = workspaceSchema.parse({
    schemaVersion: 1,
    id: "default",
    name: "Test Workspace",
    defaultTimeZone: "UTC",
    weekStart: "monday",
    aiWritePolicy: "manual_each",
    version: 1,
    createdAt: timestamp,
    updatedAt: timestamp,
  });
  await writeJsonAtomic(join(root, "workspace.json"), workspace);
  return workspace;
}

test("getDailyCapacityMinutes falls back to 480 for a legacy workspace", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-capacity-"));
  await initWorkspace(root);

  expect(await getDailyCapacityMinutes(root)).toBe(480);
});

test("getDailyCapacityMinutes returns the persisted value when present", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-capacity-"));
  const workspace = await initWorkspace(root);
  await writeJsonAtomic(
    join(root, "workspace.json"),
    workspaceSchema.parse({ ...workspace, dailyCapacityMinutes: 360 }),
  );

  expect(await getDailyCapacityMinutes(root)).toBe(360);
  // The read is side-effect free: the field stays canonical-only.
  const persisted = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );
  expect(persisted.dailyCapacityMinutes).toBe(360);
});

test("setDailyCapacityMinutes persists with a version bump and updated timestamp", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-capacity-"));
  const workspace = await initWorkspace(root);

  const updated = await setDailyCapacityMinutes(root, 360);

  expect(updated.dailyCapacityMinutes).toBe(360);
  expect(updated.version).toBe(workspace.version + 1);
  const persisted = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );
  expect(persisted.dailyCapacityMinutes).toBe(360);
  expect(await getDailyCapacityMinutes(root)).toBe(360);
});

test("setDailyCapacityMinutes rejects non-positive and non-integer values", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-capacity-"));
  const workspace = await initWorkspace(root);

  await expect(setDailyCapacityMinutes(root, 0)).rejects.toThrow();
  await expect(setDailyCapacityMinutes(root, -30)).rejects.toThrow();
  await expect(setDailyCapacityMinutes(root, 1.5)).rejects.toThrow();

  // Rejected writes leave the canonical file untouched (still unset).
  const persisted = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );
  expect(persisted.dailyCapacityMinutes).toBeUndefined();
  expect(persisted.version).toBe(workspace.version);
});

test("setDailyCapacityMinutes preserves an active timer", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-capacity-"));
  const workspace = await initWorkspace(root);
  const activeTimer = {
    itemId: "n1",
    mode: "countup" as const,
    startedAt: new Date().toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
  };
  await writeJsonAtomic(
    join(root, "workspace.json"),
    workspaceSchema.parse({ ...workspace, activeTimer }),
  );

  const updated = await setDailyCapacityMinutes(root, 300);

  expect(updated.activeTimer).toEqual(activeTimer);
  expect(updated.dailyCapacityMinutes).toBe(300);
});
