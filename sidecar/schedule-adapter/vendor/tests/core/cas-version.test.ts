import { mkdtemp, readdir } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  ScheduleError,
  commitWrite,
  deleteItem,
  ensureWorkspaceDirectories,
  getItem,
  putItem,
  workspaceSchema,
  writeJsonAtomic,
} from "@schedule-workbench/core";

async function initWorkspace(root: string): Promise<void> {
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
}

async function auditCount(root: string): Promise<number> {
  try {
    const months = await readdir(join(root, "audit"));
    const counts = await Promise.all(
      months.map((month) => readdir(join(root, "audit", month)).then((files) => files.length)),
    );
    return counts.reduce((total, count) => total + count, 0);
  } catch {
    return 0;
  }
}

test("P8: concurrent writes with the same expectedVersion — exactly one lands, version +1", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-cas-write-"));
  await initWorkspace(root);
  await putItem(root, "human", {
    id: "i1",
    projectId: "p1",
    title: "A",
    kind: "task",
    plainDate: "2026-08-24",
  });
  const before = await getItem(root, "i1");
  expect(before?.version).toBe(1);
  const auditBefore = await auditCount(root);

  const results = await Promise.allSettled([
    commitWrite(root, "put_item", [
      { id: "i1", projectId: "p1", title: "B", kind: "task", plainDate: "2026-08-24" },
      before!.version,
    ]),
    commitWrite(root, "put_item", [
      { id: "i1", projectId: "p1", title: "C", kind: "task", plainDate: "2026-08-24" },
      before!.version,
    ]),
  ]);

  const fulfilled = results.filter((result) => result.status === "fulfilled");
  const rejected = results.filter((result) => result.status === "rejected");
  expect(fulfilled).toHaveLength(1);
  expect(rejected).toHaveLength(1);
  const reason = (rejected[0] as PromiseRejectedResult).reason as ScheduleError;
  expect(reason).toBeInstanceOf(ScheduleError);
  expect(reason.code).toBe("SCHEDULE_VERSION_CONFLICT");
  expect(reason.message).toBe("version conflict for i1: expected 1, found 2");
  expect(reason.meta).toEqual({ field: "expectedVersion", details: { expectedVersion: 1, actualVersion: 2 } });

  const after = await getItem(root, "i1");
  expect(after?.version).toBe(2);
  expect(await auditCount(root)).toBe(auditBefore);
});

test("P8: a stale expectedVersion is rejected without touching the item", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-cas-stale-"));
  await initWorkspace(root);
  await putItem(root, "human", { id: "i1", projectId: "p1", title: "A", kind: "task" });
  await commitWrite(root, "put_item", [
    { id: "i1", projectId: "p1", title: "A2", kind: "task" },
    1,
  ]);

  await expect(
    commitWrite(root, "put_item", [
      { id: "i1", projectId: "p1", title: "stale", kind: "task" },
      1,
    ]),
  ).rejects.toMatchObject({ code: "SCHEDULE_VERSION_CONFLICT" });
  const item = await getItem(root, "i1");
  expect(item?.title).toBe("A2");
  expect(item?.version).toBe(2);
});

test("P8: deleteItem honours expectedVersion — stale is rejected, matching version deletes", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-cas-delete-"));
  await initWorkspace(root);
  await putItem(root, "human", { id: "i1", projectId: "p1", title: "A", kind: "task" });

  await expect(deleteItem(root, "i1", 99)).rejects.toMatchObject({
    code: "SCHEDULE_VERSION_CONFLICT",
    message: "version conflict for i1: expected 99, found 1",
  });
  expect(await getItem(root, "i1")).not.toBeNull();
  expect(await deleteItem(root, "i1", 1)).toBe(true);
  expect(await getItem(root, "i1")).toBeNull();
});

test("P8: omitting expectedVersion keeps the last-write-wins behaviour", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-cas-lww-"));
  await initWorkspace(root);
  await putItem(root, "human", { id: "i1", projectId: "p1", title: "A", kind: "task" });
  await commitWrite(root, "put_item", [
    { id: "i1", projectId: "p1", title: "B", kind: "task" },
  ]);
  const item = await getItem(root, "i1");
  expect(item?.title).toBe("B");
  expect(item?.version).toBe(2);
});
