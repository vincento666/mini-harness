import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  addStage,
  deleteStage,
  ensureWorkspaceDirectories,
  getItem,
  listStages,
  moveStage,
  putItem,
  readJson,
  recolorStage,
  renameStage,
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

async function readWorkspace(root: string): Promise<Workspace> {
  return workspaceSchema.parse(await readJson(join(root, "workspace.json")));
}

test("listStages returns an empty list for a legacy workspace without stages", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  await initWorkspace(root);

  expect(await listStages(root)).toEqual([]);
});

test("addStage appends a stage and bumps the workspace version", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  const before = await initWorkspace(root);

  const stage = await addStage(root, { title: "Draft Ideas", colorToken: "yellow" });
  expect(stage).toEqual({ id: "draft-ideas", title: "Draft Ideas", colorToken: "yellow" });

  expect(await listStages(root)).toEqual([stage]);

  const after = await readWorkspace(root);
  expect(after.version).toBe(before.version + 1);
  expect(after.stages).toEqual([stage]);
});

test("addStage generates unique fallback ids for non-Latin and colliding slugs", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  await initWorkspace(root);

  const first = await addStage(root, { title: "草稿", colorToken: "red" });
  expect(first.id).toMatch(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);

  const second = await addStage(root, { title: "校对", colorToken: "blue" });
  expect(second.id).toMatch(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);
  expect(second.id).not.toBe(first.id);

  // Same generated slug as an existing stage with a different title: no overwrite.
  const alpha = await addStage(root, { title: "Alpha One", colorToken: "teal" });
  expect(alpha.id).toBe("alpha-one");
  const colliding = await addStage(root, { title: "alpha-one", colorToken: "pink" });
  expect(colliding.id).not.toBe(alpha.id);

  const stages = await listStages(root);
  expect(stages).toHaveLength(4);
  expect(stages.find((stage) => stage.id === "alpha-one")?.title).toBe("Alpha One");
});

test("renameStage updates the title and throws for an unknown id", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  await initWorkspace(root);
  const stage = await addStage(root, { title: "Draft", colorToken: "red" });

  const renamed = await renameStage(root, stage.id, "草稿池");
  expect(renamed).toEqual({ ...stage, title: "草稿池" });
  expect((await listStages(root))[0]?.title).toBe("草稿池");

  await expect(renameStage(root, "missing", "x")).rejects.toThrow();
  await expect(renameStage(root, stage.id, "   ")).rejects.toThrow();
});

test("recolorStage updates the color token and throws for an unknown id", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  await initWorkspace(root);
  const stage = await addStage(root, { title: "Draft", colorToken: "red" });

  const recolored = await recolorStage(root, stage.id, "yellow");
  expect(recolored).toEqual({ ...stage, colorToken: "yellow" });
  expect((await listStages(root))[0]?.colorToken).toBe("yellow");

  await expect(recolorStage(root, "missing", "blue")).rejects.toThrow();
});

test("moveStage swaps with the neighbour and is a no-op at the edges", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  const before = await initWorkspace(root);
  const a = await addStage(root, { title: "Alpha", colorToken: "blue" });
  const b = await addStage(root, { title: "Beta", colorToken: "green" });
  const c = await addStage(root, { title: "Gamma", colorToken: "pink" });

  await moveStage(root, b.id, "up");
  expect((await listStages(root)).map((stage) => stage.id)).toEqual([
    b.id,
    a.id,
    c.id,
  ]);

  await moveStage(root, b.id, "up");
  const afterEdge = await readWorkspace(root);
  expect((await listStages(root)).map((stage) => stage.id)).toEqual([
    b.id,
    a.id,
    c.id,
  ]);
  // Edge no-op must not bump the workspace version.
  expect(afterEdge.version).toBe(before.version + 4);

  await moveStage(root, b.id, "down");
  expect((await listStages(root)).map((stage) => stage.id)).toEqual([
    a.id,
    b.id,
    c.id,
  ]);

  await expect(moveStage(root, "missing", "up")).rejects.toThrow();
});

test("deleteStage removes the stage and clears stageId on referencing items", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-stages-"));
  await initWorkspace(root);
  const keep = await addStage(root, { title: "Keep", colorToken: "blue" });
  const drop = await addStage(root, { title: "Drop", colorToken: "red" });

  const affectedResult = await putItem(root, "human", {
    id: "item-a",
    projectId: null,
    title: "Affected",
    kind: "task",
    stageId: drop.id,
  });
  const untouchedResult = await putItem(root, "human", {
    id: "item-b",
    projectId: null,
    title: "Untouched",
    kind: "task",
    stageId: keep.id,
  });
  if (affectedResult.status !== "applied" || untouchedResult.status !== "applied") {
    throw new Error("expected human puts to apply directly");
  }

  await deleteStage(root, drop.id);

  expect((await listStages(root)).map((stage) => stage.id)).toEqual([keep.id]);

  const affected = await getItem(root, "item-a");
  expect(affected?.stageId).toBeUndefined();
  expect(affected?.version).toBe(affectedResult.record.version + 1);

  const untouched = await getItem(root, "item-b");
  expect(untouched?.stageId).toBe(keep.id);
  expect(untouched?.version).toBe(untouchedResult.record.version);

  await expect(deleteStage(root, drop.id)).rejects.toThrow();
});
