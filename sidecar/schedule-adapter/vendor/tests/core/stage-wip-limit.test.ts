import { readFileSync } from "node:fs";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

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
  stageSchema,
  workspaceSchema,
  writeJsonAtomic,
  type Stage,
  type Workspace,
} from "@schedule-workbench/core";

// 013.2 — the ONE optional `wipLimit` field on the stage, and the five stage
// paths the contract measured.
//
// Acceptance item 5: `stageSchema` gains `wipLimit?: number` (a positive
// integer), `schemaVersion` stays 1, there is no migration, and a stage FILE
// without the field parses unchanged.
//
// Acceptance item 6: `addStage` with an explicit id that hits an EXISTING
// stage REPLACES the whole stage object on this tree, so `wipLimit` must
// survive `addStage`, `renameStage`, `recolorStage`, `moveStage` and the
// delete / undo path — each pinned here, in ONE test per path, so a mutation
// that breaks one path reds ITS OWN pin and the round records WHICH step.
//
// The stage-with-a-limit state is produced by WRITING THE WORKSPACE FILE
// directly (the way an imported or hand-edited workspace carries it), not by
// asking a writer to produce it: a pin that can only see a field its own
// writer just wrote cannot show that the READ path keeps it.
//
// Acceptance item 2 is the OTHER half of this file: two COUNTER-PROOFS of
// behaviour that already exists — an `actor: "ai"` write under
// `aiWritePolicy: manual_each` still lands as a PENDING proposal, and the
// assignee referential rule still rejects a dangling reference. They are
// pinned, not built.

async function initWorkspace(
  root: string,
  stages?: Stage[],
): Promise<Workspace> {
  await ensureWorkspaceDirectories(root);
  const timestamp = new Date().toISOString();
  const workspace = workspaceSchema.parse({
    schemaVersion: 1,
    id: "default",
    name: "Test Workspace",
    defaultTimeZone: "UTC",
    weekStart: "monday",
    aiWritePolicy: "manual_each",
    ...(stages ? { stages } : {}),
    version: 1,
    createdAt: timestamp,
    updatedAt: timestamp,
  });
  await writeJsonAtomic(join(root, "workspace.json"), workspace);
  return workspace;
}

async function tempRoot(): Promise<string> {
  return mkdtemp(join(tmpdir(), "sw-core-wip-limit-"));
}

/**
 * Write the workspace file with a stage that CARRIES a limit, bypassing the
 * schema so the field really is on disk. The read path is what every pin below
 * exercises.
 */
async function seedStageWithLimit(root: string, limit = 2): Promise<Stage> {
  await ensureWorkspaceDirectories(root);
  const timestamp = new Date().toISOString();
  const stage = {
    id: "s-doing",
    title: "进行",
    colorToken: "green",
    wipLimit: limit,
  } as Stage;
  await writeJsonAtomic(join(root, "workspace.json"), {
    schemaVersion: 1,
    id: "default",
    name: "Test Workspace",
    defaultTimeZone: "UTC",
    weekStart: "monday",
    aiWritePolicy: "manual_each",
    stages: [stage],
    version: 1,
    createdAt: timestamp,
    updatedAt: timestamp,
  });
  return stage;
}

async function readWorkspace(root: string): Promise<Workspace> {
  return workspaceSchema.parse(await readJson(join(root, "workspace.json")));
}

// ---------------------------------------------------------------------------
// The restore call the SURFACE makes, read off the surface.
// ---------------------------------------------------------------------------
//
// This helper exists because of a Blocker. The pin that used to stand where the
// delete / undo pin now stands passed `wipLimit` explicitly and claimed in a
// comment to be "the same call the stage surface's restore makes". It was not:
// `web/app/prototype/workspace.tsx`'s `stage-delete` arm sent only
// `{ id, title, colorToken }`, so the limit lived on the client's optimistic
// state and was never written back — gone on the next read of the file. A pin
// must never claim to mirror a call it does not mirror, so this one READS the
// call.
//
// WHAT THE READ CAN AND CANNOT PROVE. It proves the surface's restore call
// NAMES the recorded stage's `wipLimit` — a drift back to a three-field call
// reds it. It does NOT prove the value reached the file; that is the browser
// pin's job ("deleting a stage and undoing restores its WIP limit"), which
// drives the gesture and reads the file back. What this read does give the
// service side is the exact field set to feed `addStage`, so the behavioural
// half below runs against the shape the surface really sends.

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");

/** Comments blanked, line count preserved: prose must not satisfy a code check. */
function codeOf(source: string): string {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, (block) => block.replace(/[^\n]/g, " "))
    .replace(/(^|[^:"'`\\])\/\/.*$/gm, "$1");
}

/**
 * The surface's `stage-delete` undo arm, as CODE — the one place the delete is
 * undone. Fails loudly rather than returning an empty string if the arm, or its
 * single `adapter.createStage(` call, has moved.
 */
function stageDeleteRestoreArm(): string {
  const surface = codeOf(
    readFileSync(join(repoRoot, "web/app/prototype/workspace.tsx"), "utf8"),
  );
  const start = surface.indexOf('case "stage-delete":');
  expect(start).toBeGreaterThan(-1);
  const armEnd = surface.indexOf("return;", start);
  expect(armEnd).toBeGreaterThan(start);
  const arm = surface.slice(start, armEnd);
  // ONE restore call in this arm: the pin below reads that call, so a second
  // one would make "the restore call" ambiguous rather than merely stale.
  expect(arm.match(/adapter\.createStage\(/g) ?? []).toHaveLength(1);
  return arm;
}

// ---------------------------------------------------------------------------
// Acceptance item 5 — the field, and an ABSENT field.
// ---------------------------------------------------------------------------

test("013.2 stageSchema carries an optional positive-integer wipLimit", () => {
  const withLimit = stageSchema.parse({
    id: "s-doing",
    title: "进行",
    colorToken: "green",
    wipLimit: 3,
  });
  expect(withLimit.wipLimit).toBe(3);

  // ABSENT means "no limit" — the field is not there at all.
  const without = stageSchema.parse({ id: "s-todo", title: "待办", colorToken: "blue" });
  expect("wipLimit" in without).toBe(false);

  // A positive INTEGER — the schema's own rule, so every write path inherits it.
  for (const invalid of [0, -1, 1.5, "3"]) {
    expect(() =>
      stageSchema.parse({ id: "s-x", title: "x", colorToken: "red", wipLimit: invalid }),
    ).toThrow();
  }
});

test("013.2 a workspace file without the field parses unchanged and keeps schemaVersion 1", async () => {
  const root = await tempRoot();
  await initWorkspace(root, [{ id: "s-ready", title: "准备", colorToken: "blue" }]);

  const workspace = await readWorkspace(root);
  // No migration, schemaVersion still 1, and the legacy stage is byte-equal.
  expect(workspace.schemaVersion).toBe(1);
  expect(workspace.stages).toEqual([{ id: "s-ready", title: "准备", colorToken: "blue" }]);
  expect("wipLimit" in (workspace.stages?.[0] ?? {})).toBe(false);

  // And a stage that CARRIES the field survives the same parse — through the
  // SERVICE's own read, not only through a schema call in this file: a stage
  // writer that strips on read is exactly the defect this clause names.
  const limited = await seedStageWithLimit(root, 4);
  const after = await readWorkspace(root);
  expect(after.schemaVersion).toBe(1);
  expect(after.stages?.[0]).toEqual(limited);
  expect(await listStages(root)).toEqual([limited]);
});

// ---------------------------------------------------------------------------
// Acceptance item 6 — no stage path silently drops the field.
// ---------------------------------------------------------------------------

test("013.2 addStage keeps the limit of the stage it replaces", async () => {
  const root = await tempRoot();
  await seedStageWithLimit(root, 2);

  // An EXPLICIT id that hits the existing stage replaces the whole object —
  // the measured trap. The replacement carries no limit of its own.
  const replaced = await addStage(root, {
    id: "s-doing",
    title: "进行中",
    colorToken: "blue",
  });
  expect(replaced.title).toBe("进行中");
  expect(replaced.wipLimit).toBe(2);

  // …and it really is on disk, not only in the returned object.
  expect((await listStages(root))[0]?.wipLimit).toBe(2);
});

test("013.2 addStage writes an explicit limit for a recreated stage", async () => {
  const root = await tempRoot();
  await initWorkspace(root);

  const created = await addStage(root, {
    title: "评审",
    colorToken: "purple",
    wipLimit: 1,
  });
  expect(created.wipLimit).toBe(1);
  expect((await listStages(root))[0]?.wipLimit).toBe(1);

  // A new stage added WITHOUT a limit carries none.
  const plain = await addStage(root, { title: "归档", colorToken: "teal" });
  expect("wipLimit" in plain).toBe(false);
});

test("013.2 renameStage keeps the limit", async () => {
  const root = await tempRoot();
  await seedStageWithLimit(root, 2);

  const renamed = await renameStage(root, "s-doing", "正在做");
  expect(renamed.title).toBe("正在做");
  expect(renamed.wipLimit).toBe(2);
  expect((await listStages(root))[0]?.wipLimit).toBe(2);
});

test("013.2 recolorStage keeps the limit", async () => {
  const root = await tempRoot();
  await seedStageWithLimit(root, 2);

  const recolored = await recolorStage(root, "s-doing", "yellow");
  expect(recolored.colorToken).toBe("yellow");
  expect(recolored.wipLimit).toBe(2);
  expect((await listStages(root))[0]?.wipLimit).toBe(2);
});

test("013.2 moveStage moves the stage without dropping its limit", async () => {
  const root = await tempRoot();
  await initWorkspace(root, [
    { id: "s-a", title: "A", colorToken: "blue" },
    { id: "s-doing", title: "进行", colorToken: "green", wipLimit: 2 } as Stage,
  ]);

  const moved = await moveStage(root, "s-doing", "up");
  expect(moved.map((stage) => stage.id)).toEqual(["s-doing", "s-a"]);
  // The stage OBJECT travels intact: id, title, colour and the limit.
  expect(moved[0]).toEqual({ id: "s-doing", title: "进行", colorToken: "green", wipLimit: 2 });
  expect((await listStages(root))[0]?.wipLimit).toBe(2);
});

test("013.2 the delete / undo restore sends the recorded stage's limit, and addStage keeps it", async () => {
  // 1. THE CALL THE SURFACE MAKES. Read, not assumed — see
  //    `stageDeleteRestoreArm`. A restore that names only id / title /
  //    colorToken reds HERE, at this assertion.
  const arm = stageDeleteRestoreArm();
  expect(arm).toMatch(/wipLimit:\s*restored\.wipLimit/);

  // 2. THE SERVICE, FED THAT SHAPE ON THE REAL SEQUENCE. The undo entry's
  //    snapshot IS the recorded stage, so the restore's input is the recorded
  //    stage's own fields — derived from it, never a literal.
  const root = await tempRoot();
  const recorded = await seedStageWithLimit(root, 2);
  await deleteStage(root, recorded.id);
  expect(await listStages(root)).toEqual([]);

  const restored = await addStage(root, {
    id: recorded.id,
    title: recorded.title,
    colorToken: recorded.colorToken,
    ...(recorded.wipLimit !== undefined ? { wipLimit: recorded.wipLimit } : {}),
  });
  expect(restored).toEqual({ ...recorded });
  // …on disk, which is the half the Blocker was about: the client's own copy
  // always looked right.
  expect((await listStages(root))[0]).toEqual({ ...recorded });

  // 3. A RECORDED STAGE THAT NEVER HAD A LIMIT IS RESTORED WITHOUT ONE. The
  //    restore must not invent the field — an absent `wipLimit` is what renders
  //    exactly as 013.1 rendered.
  const bareRoot = await tempRoot();
  await initWorkspace(bareRoot, [{ id: "s-bare", title: "无", colorToken: "red" }]);
  const recordedBare = (await listStages(bareRoot))[0] as Stage;
  await deleteStage(bareRoot, "s-bare");
  const restoredBare = await addStage(bareRoot, {
    id: recordedBare.id,
    title: recordedBare.title,
    colorToken: recordedBare.colorToken,
    ...(recordedBare.wipLimit !== undefined ? { wipLimit: recordedBare.wipLimit } : {}),
  });
  expect("wipLimit" in restoredBare).toBe(false);
  expect((await listStages(bareRoot))[0]).toEqual({ ...recordedBare });
});

test("013.2 the limit can be set and cleared through the stage service", async () => {
  const root = await tempRoot();
  await initWorkspace(root, [{ id: "s-doing", title: "进行", colorToken: "green" }]);

  // The export is looked up at CALL time: a static named import of a symbol
  // that does not exist yet is a module-load error, and a load error is not
  // an assertion failure.
  const core = (await import("@schedule-workbench/core")) as unknown as Record<string, unknown>;
  const setStageWipLimit = core.setStageWipLimit as (
    root: string,
    id: string,
    wipLimit: number | null,
  ) => Promise<Stage>;
  expect(typeof setStageWipLimit).toBe("function");

  const set = await setStageWipLimit(root, "s-doing", 3);
  expect(set.wipLimit).toBe(3);
  expect((await listStages(root))[0]?.wipLimit).toBe(3);

  // An explicit null CLEARS it: the field is GONE, not set to null — the same
  // shape an absent field has, so the board renders exactly as 013.1 rendered.
  const cleared = await setStageWipLimit(root, "s-doing", null);
  expect("wipLimit" in cleared).toBe(false);
  expect("wipLimit" in ((await listStages(root))[0] ?? {})).toBe(false);
});

// ---------------------------------------------------------------------------
// Acceptance item 2 — two counter-proofs of EXISTING behaviour.
// ---------------------------------------------------------------------------

test("013.2 the move's shape written by an actor of ai under manual_each stays a PENDING proposal", async () => {
  const root = await tempRoot();
  await initWorkspace(root, [{ id: "s-doing", title: "进行", colorToken: "green" }]);
  const applied = await putItem(root, "human", {
    id: "item-a",
    projectId: null,
    title: "待移动",
    kind: "task",
  });
  expect(applied.status).toBe("applied");

  // The move's OWN shape: the full record with a different stageId, written by
  // the agent actor. Under `manual_each` it must NOT land — it becomes a
  // pending proposal, and the item on disk keeps its stage.
  const proposed = await putItem(root, "ai", {
    id: "item-a",
    projectId: null,
    title: "待移动",
    kind: "task",
    stageId: "s-doing",
  });
  expect(proposed.status).toBe("pending");
  if (proposed.status !== "pending") return;
  expect(proposed.proposalId).toMatch(/^[0-9a-f-]{36}$/);

  // The canonical item is untouched — no stageId, same version.
  const onDisk = await getItem(root, "item-a");
  expect(onDisk?.stageId).toBeUndefined();
  expect(onDisk?.version).toBe(1);

  // The proposal file exists and carries the pending operation.
  const proposal = (await readJson(join(root, "proposals", `${proposed.proposalId}.json`))) as {
    state: string;
    operations: { state: string; record: { stageId?: string } }[];
  };
  expect(proposal.state).toBe("pending");
  expect(proposal.operations[0]?.state).toBe("pending");
  expect(proposal.operations[0]?.record.stageId).toBe("s-doing");
});

test("013.2 the assignee referential rule still rejects a dangling reference", async () => {
  const root = await tempRoot();
  await initWorkspace(root);
  await writeJsonAtomic(join(root, "workspace.json"), {
    ...(await readWorkspace(root)),
    members: [{ id: "m-1", name: "我", role: "admin" }],
  });

  // The valid reference still lands…
  const applied = await putItem(root, "human", {
    id: "item-ok",
    projectId: null,
    title: "有负责人",
    kind: "task",
    assigneeId: "m-1",
  });
  expect(applied.status).toBe("applied");

  // …and a dangling one is still rejected, for BOTH actors, with no write.
  for (const actor of ["human", "ai"] as const) {
    await expect(
      putItem(root, actor, {
        id: `item-${actor}`,
        projectId: null,
        title: "悬空负责人",
        kind: "task",
        assigneeId: "m-missing",
      }),
    ).rejects.toThrow();
    expect(await getItem(root, `item-${actor}`)).toBeNull();
  }
});
