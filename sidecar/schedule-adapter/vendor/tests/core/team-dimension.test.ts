import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  addMember,
  enableTeamDimension,
  ensureWorkspaceDirectories,
  getItem,
  putItem,
  readJson,
  removeMember,
  seedDefaultStages,
  workspaceSchema,
  writeJsonAtomic,
  type Stage,
  type Workspace,
} from "@schedule-workbench/core";

// 012.1 — the team dimension, modelled but not enforced.
//
// The service-level claims of the contract (items 1, 3, 4, 5 and 6) live here:
// they have no user-visible surface of their own, so the contract's rule is
// "a core unit test where the claim is service-level".
//
// WHY EACH PIN BEGINS WITH AN EXISTENCE ASSERTION. The service entry points
// this unit adds do not exist on the tree BEFORE the product change, and the
// RED for those pins has to land AT AN ASSERTION — a compile error is not
// evidence. Measured against THIS repository's real package and the real
// vitest config (the Checker's experiment, round 3): a static import of a
// missing export COLLECTS normally and the binding is `undefined` at run
// time, so the first line of each such pin is
// `expect(typeof fn).toBe("function")` and the pre-change run reds THERE.
// The imports below are ORDINARY STATIC IMPORTS, so `pnpm run typecheck`
// checks every signature this file declares against the real export — a
// lookup would have blinded it.

/** A legacy workspace file — no `members`, `schemaVersion` 1. */
const LEGACY_WORKSPACE = {
  schemaVersion: 1,
  id: "default",
  name: "Test Workspace",
  defaultTimeZone: "UTC",
  weekStart: "monday",
  aiWritePolicy: "manual_each",
  version: 1,
  createdAt: "2026-01-01T00:00:00.000Z",
  updatedAt: "2026-01-01T00:00:00.000Z",
} as const;

/** The four default stages, as the seed writes them — the FULL objects. */
const SEEDED_STAGES: Stage[] = [
  { id: "todo", title: "待办", colorToken: "blue" },
  { id: "doing", title: "进行中", colorToken: "green" },
  { id: "review", title: "待评审", colorToken: "purple" },
  { id: "done", title: "完成", colorToken: "teal" },
];

/**
 * Write the workspace file RAW — the object is written verbatim, so a
 * `members` array survives on disk even on a tree whose schema does not know
 * the field yet. That is exactly the "an old workspace file parses unchanged"
 * shape the contract asks about.
 */
async function initWorkspace(root: string, extra: Record<string, unknown> = {}): Promise<void> {
  await ensureWorkspaceDirectories(root);
  await writeJsonAtomic(join(root, "workspace.json"), { ...LEGACY_WORKSPACE, ...extra });
}

async function readWorkspace(root: string): Promise<Workspace> {
  return workspaceSchema.parse(await readJson(join(root, "workspace.json")));
}

async function tempRoot(): Promise<string> {
  return mkdtemp(join(tmpdir(), "sw-core-team-"));
}

// ---------------------------------------------------------------------------
// Item 1 — the workspace carries an OPTIONAL `members[]`; an old workspace
// file is unchanged; `schemaVersion` stays 1.
// ---------------------------------------------------------------------------

test("012.1 an old workspace file parses under the new schema and keeps every existing field", async () => {
  const root = await tempRoot();
  await initWorkspace(root);

  const parsed = workspaceSchema.parse(await readJson(join(root, "workspace.json")));

  // The field's ABSENCE means the team dimension is off.
  expect(parsed.members).toBeUndefined();
  // Every existing field is byte-identical, and the schema version is still 1.
  expect(parsed).toEqual(LEGACY_WORKSPACE);
  expect(parsed.schemaVersion).toBe(1);
});

test("012.1 a workspace that carries members round-trips them unchanged", async () => {
  const members = [{ id: "m-1", name: "我", role: "admin", agent: false }] as const;
  const root = await tempRoot();
  await initWorkspace(root, { members });

  const parsed = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );

  expect(parsed.members).toEqual([{ id: "m-1", name: "我", role: "admin", agent: false }]);
  // The other fields are untouched by the new one.
  expect(parsed.schemaVersion).toBe(1);
  expect(parsed.weekStart).toBe("monday");
});

test("012.1 two members may not share an id", async () => {
  expect(typeof addMember).toBe("function");

  const root = await tempRoot();
  await initWorkspace(root);

  await addMember(root, { id: "m-dup", name: "甲", role: "member" });
  const before = await readWorkspace(root);

  // The second member with the SAME id is rejected, and NOTHING is written.
  await expect(
    addMember(root, { id: "m-dup", name: "乙", role: "guest" }),
  ).rejects.toThrow();
  const after = await readWorkspace(root);
  expect(after.members).toEqual(before.members);
  expect(after.version).toBe(before.version);
});

// ---------------------------------------------------------------------------
// Item 3 — the four default stages are seeded once and the seed is idempotent.
// ---------------------------------------------------------------------------

test("012.1 the stage seed is idempotent and never overwrites a renamed, recoloured or reordered default", async () => {
  expect(typeof seedDefaultStages).toBe("function");

  const seeded = seedDefaultStages([]);
  expect(seeded).toEqual(SEEDED_STAGES);

  // Idempotent: a second seed adds no duplicate and changes nothing.
  const again = seedDefaultStages(seeded);
  expect(again).toEqual(seeded);
  expect(again).toHaveLength(4);

  // A RENAMED default is not overwritten.
  const renamed: Stage[] = seeded.map((stage) =>
    stage.id === "todo" ? { ...stage, title: "我的待办" } : stage,
  );
  expect(seedDefaultStages(renamed)).toEqual(renamed);

  // A RECOLOURED default is not overwritten.
  const recoloured: Stage[] = seeded.map((stage) =>
    stage.id === "doing" ? { ...stage, colorToken: "red" as const } : stage,
  );
  expect(seedDefaultStages(recoloured)).toEqual(recoloured);

  // A REORDERED list is not reordered back.
  const reordered = [...seeded].reverse();
  expect(seedDefaultStages(reordered)).toEqual(reordered);

  // A default DELETED while any other default id survives is not resurrected.
  const deleted = seeded.filter((stage) => stage.id !== "todo");
  expect(seedDefaultStages(deleted)).toEqual(deleted);

  // A workspace that already carries its own stages keeps them, and the four
  // defaults are appended after them.
  const custom: Stage[] = [{ id: "draft", title: "草稿", colorToken: "yellow" }];
  expect(seedDefaultStages(custom)).toEqual([...custom, ...SEEDED_STAGES]);

  // NOT COVERED — the post-acceptance waiver of 2026-12-10: when the human
  // deletes ALL FOUR default stages, turns the dimension off and turns it on
  // again, the seed writes the four defaults again. That path is WAIVED, not
  // met, and this pin makes no claim about it.
});

// ---------------------------------------------------------------------------
// Item 4 — the turn-on is ONE explicit action and it writes in ONE pass.
// ---------------------------------------------------------------------------

test("012.1 the turn-on writes the first member and the four default stages in one pass", async () => {
  expect(typeof enableTeamDimension).toBe("function");

  const root = await tempRoot();
  await initWorkspace(root);
  const before = await readWorkspace(root);

  const after = await enableTeamDimension(root, "我");

  // The first member is an admin whose name is what the human typed.
  expect(after.members).toHaveLength(1);
  expect(after.members?.[0]?.name).toBe("我");
  expect(after.members?.[0]?.role).toBe("admin");
  expect(after.members?.[0]?.id).toMatch(/^m-[0-9a-f]{8}$/);

  // The four default stages land as ordinary rows in the EXISTING stage array.
  expect(after.stages).toEqual(SEEDED_STAGES);

  // ONE pass: the workspace version moves by exactly +1.
  expect(after.version).toBe(before.version + 1);

  // The write landed on disk.
  const onDisk = await readWorkspace(root);
  expect(onDisk.members).toEqual(after.members);
  expect(onDisk.stages).toEqual(after.stages);
});

test("012.1 a second turn-on is a no-op", async () => {
  expect(typeof enableTeamDimension).toBe("function");

  const root = await tempRoot();
  await initWorkspace(root);

  const first = await enableTeamDimension(root, "我");
  const second = await enableTeamDimension(root, "另一个");

  // No second member, no second set of stages, and NO version bump.
  expect(second.members).toEqual(first.members);
  expect(second.stages).toEqual(first.stages);
  expect(second.version).toBe(first.version);
});

// ---------------------------------------------------------------------------
// Item 5 — a dangling `assigneeId` is rejected and the write does not land.
// ---------------------------------------------------------------------------

test("012.1 an item's assigneeId must reference a member that exists", async () => {
  const root = await tempRoot();
  await initWorkspace(root, {
    members: [{ id: "m-1", name: "我", role: "admin", agent: false }],
  });

  // The valid reference lands.
  const applied = await putItem(root, "human", {
    id: "item-a",
    projectId: null,
    title: "有负责人",
    kind: "task",
    assigneeId: "m-1",
  });
  expect(applied.status).toBe("applied");
  if (applied.status !== "applied") return;
  expect(applied.record.assigneeId).toBe("m-1");

  // The dangling reference is rejected, and the write does NOT land.
  await expect(
    putItem(root, "human", {
      id: "item-b",
      projectId: null,
      title: "悬空负责人",
      kind: "task",
      assigneeId: "m-does-not-exist",
    }),
  ).rejects.toThrow();
  expect(await getItem(root, "item-b")).toBeNull();
});

test("012.1 an item without an assigneeId is written unchanged", async () => {
  const root = await tempRoot();
  await initWorkspace(root, {
    members: [{ id: "m-1", name: "我", role: "admin", agent: false }],
  });

  const applied = await putItem(root, "human", {
    id: "item-a",
    projectId: null,
    title: "没有负责人",
    kind: "task",
  });
  expect(applied.status).toBe("applied");
  if (applied.status !== "applied") return;
  expect(applied.record.assigneeId).toBeUndefined();
});

// ---------------------------------------------------------------------------
// Item 6 — removing the last member returns the workspace to "off", and the
// seeded stages are left ALONE — the FULL stage objects, not their ids: a
// removal that renamed or recoloured a stage would pass an id-only
// comparison.
// ---------------------------------------------------------------------------

test("012.1 removing the last member leaves no members field and leaves the stages alone", async () => {
  expect(typeof enableTeamDimension).toBe("function");
  expect(typeof removeMember).toBe("function");

  const root = await tempRoot();
  await initWorkspace(root);
  await enableTeamDimension(root, "我");

  const memberId = (await readWorkspace(root)).members?.[0]?.id;
  expect(typeof memberId).toBe("string");

  await removeMember(root, memberId as string);

  const after = await readWorkspace(root);
  // The `members` field is GONE — not an empty array.
  expect(after.members).toBeUndefined();
  expect("members" in after).toBe(false);
  // The seeded stages are left ALONE: the same objects, in the same order —
  // id, title and colour token.
  expect(after.stages).toEqual(SEEDED_STAGES);
});
