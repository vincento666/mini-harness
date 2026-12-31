import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  deleteProject,
  ensureWorkspaceDirectories,
  getItem,
  listItems,
  listProjects,
  putItem,
  putProject,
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

test("deleteProject removes the project and cascades to its items", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-delproj-"));
  await initWorkspace(root);

  const alpha = await putProject(root, { id: "alpha", title: "Alpha" });
  await putProject(root, { id: "beta", title: "Beta" });
  await putItem(root, "human", {
    id: "item-a",
    projectId: alpha.id,
    title: "A1",
    kind: "task",
    plainDate: "2026-08-24",
  });
  await putItem(root, "human", {
    id: "item-b",
    projectId: "beta",
    title: "B1",
    kind: "task",
    plainDate: "2026-08-24",
  });
  // Undated item of alpha must also cascade.
  await putItem(root, "human", {
    id: "item-c",
    projectId: alpha.id,
    title: "A2 undated",
    kind: "task",
  });

  const deleted = await deleteProject(root, "alpha");
  expect(deleted).toBe(true);

  const projects = await listProjects(root);
  expect(projects.map((p) => p.id)).toEqual(["beta"]);

  const { canonical } = await listItems(root, false);
  expect(canonical.map((i) => i.id)).toEqual(["item-b"]);
  expect(await getItem(root, "item-a")).toBeNull();
  expect(await getItem(root, "item-c")).toBeNull();
});

test("deleteProject returns false for missing or malformed ids", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-delproj-"));
  await initWorkspace(root);
  await putProject(root, { id: "alpha", title: "Alpha" });

  expect(await deleteProject(root, "missing")).toBe(false);
  // Traversal-encoded ids must never reach the filesystem.
  expect(await deleteProject(root, "..%2Falpha")).toBe(false);
  expect(await deleteProject(root, "../alpha")).toBe(false);
  expect((await listProjects(root)).map((p) => p.id)).toEqual(["alpha"]);
});
