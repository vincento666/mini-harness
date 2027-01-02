import { AsyncLocalStorage } from "node:async_hooks";
import { randomUUID } from "node:crypto";
import { cp, rm, unlink as unlinkRaw } from "node:fs/promises";
import { basename, join, relative } from "node:path";

import { z } from "zod";

import { auditEventSchema } from "../domain/audit.js";
import {
  itemInputSchema,
  itemSchema,
  type ItemInput,
  type ScheduleItem,
} from "../domain/item.js";
import {
  proposalSchema,
  type Proposal,
} from "../domain/proposal.js";
import {
  activeTimerSchema,
  aiWritePolicySchema,
  DEFAULT_DAILY_CAPACITY_MINUTES,
  memberSchema,
  membersSchema,
  weekStartSchema,
  workspaceSchema,
  type ActiveTimer,
  type Member,
  type MemberRole,
  type TimerMode,
  type Workspace,
} from "../domain/workspace.js";
import {
  projectColorTokenSchema,
  projectSchema,
  type Project,
  type ProjectColorToken,
} from "../domain/project.js";
import {
  seedDefaultStages,
  stageSchema,
  type Stage,
  type StageColorToken,
} from "../domain/stage.js";
import {
  readJson,
  readJsonDirectory,
  readJsonIfExists,
  writeJsonAtomic as writeJsonRaw,
} from "../storage/json-files.js";
import { importWorkspace } from "./transfer.js";

export interface PendingItem {
  proposalId: string;
  operationId: string;
  record: ScheduleItem;
}

function createItem(
  input: ItemInput,
  previous: ScheduleItem | undefined,
): ScheduleItem {
  const timestamp = new Date().toISOString();
  return itemSchema.parse({
    ...input,
    schemaVersion: 1,
    projectId: input.projectId ?? null,
    status: input.status ?? "planned",
    version: previous ? previous.version + 1 : 1,
    createdAt: previous?.createdAt ?? timestamp,
    updatedAt: timestamp,
  });
}

async function writePutItemAudit(
  root: string,
  actor: "human" | "ai",
  policy: "human_direct" | "manual_each" | "auto_apply",
  before: ScheduleItem | null,
  record: ScheduleItem,
): Promise<void> {
  const id = randomUUID();
  const createdAt = new Date().toISOString();
  const event = auditEventSchema.parse({
    schemaVersion: 1,
    id,
    actor,
    action: "put_item",
    policy,
    before,
    after: record,
    createdAt,
  });
  await writeJsonAtomic(
    join(root, "audit", createdAt.slice(0, 7), `${id}.json`),
    event,
  );
}

/**
 * 012.1: an item's `assigneeId` must reference a member that EXISTS in the
 * workspace. This is a DATA rule — "this pointer points at nothing" — never
 * a permission rule. The failure is a ZodError, so the HTTP route's existing
 * ZodError → 400 mapping applies and the write never lands.
 */
function assertAssigneeExists(workspace: Workspace, assigneeId: string | undefined): void {
  if (assigneeId === undefined) {
    return;
  }
  const members = workspace.members ?? [];
  z.object({
    assigneeId: z
      .string()
      .refine(
        (id) => members.some((member) => member.id === id),
        { message: "assigneeId must reference a member that exists in this workspace" },
      ),
  }).parse({ assigneeId });
}

/**
 * P8（CAS）：比较与写在同一 per-root 串行队列内完成——调用方把 `expectedVersion`
 * 传进来，core 在队列里读目标 item 的当前 `version` 再决定写不写。
 * 不匹配抛 `SCHEDULE_VERSION_CONFLICT`，写不落盘、audit 不增、journal 不动。
 */
function assertExpectedVersion(
  id: string,
  actualVersion: number,
  expectedVersion: number | undefined,
): void {
  if (expectedVersion === undefined) {
    return;
  }
  if (actualVersion !== expectedVersion) {
    throw new ScheduleError(
      "SCHEDULE_VERSION_CONFLICT",
      `version conflict for ${id}: expected ${expectedVersion}, found ${actualVersion}`,
      undefined,
      {
        field: "expectedVersion",
        details: { expectedVersion, actualVersion },
      },
    );
  }
}

export async function putItem(
  root: string,
  actor: "human" | "ai",
  input: unknown,
  expectedVersion?: number,
): Promise<
  | { status: "pending"; proposalId: string; operationId: string; record: ScheduleItem }
  | { status: "applied"; record: ScheduleItem }
> {
  const workspace = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );
  const parsedInput = itemInputSchema.parse(input);
  // 012.1: the referential rule lives in the SINGLE item write funnel, so it
  // binds every path that writes an item — the human route, the AI route and
  // the proposal path alike.
  assertAssigneeExists(workspace, parsedInput.assigneeId);
  const itemPath = join(root, "items", `${parsedInput.id}.json`);
  const existingDocument = await readJsonIfExists(itemPath);
  const previous = existingDocument
    ? itemSchema.parse(existingDocument)
    : undefined;
  // P8: compare-then-write happens HERE, inside the op the per-root queue
  // serializes — a concurrent write with the same expectedVersion cannot slip
  // between the comparison and the write.
  assertExpectedVersion(parsedInput.id, previous?.version ?? 0, expectedVersion);
  const record = createItem(parsedInput, previous);

  if (actor === "human") {
    await writeJsonAtomic(itemPath, record);
    return { status: "applied", record };
  }

  if (workspace.aiWritePolicy === "manual_each") {
    const proposalId = randomUUID();
    const operationId = randomUUID();
    const timestamp = new Date().toISOString();
    const proposal = proposalSchema.parse({
      schemaVersion: 1,
      id: proposalId,
      actor: "ai",
      state: "pending",
      operations: [
        {
          id: operationId,
          type: "put_item",
          state: "pending",
          baseVersion: previous?.version ?? null,
          record,
        },
      ],
      createdAt: timestamp,
      updatedAt: timestamp,
    });
    await writeJsonAtomic(
      join(root, "proposals", `${proposalId}.json`),
      proposal,
    );
    return { status: "pending", proposalId, operationId, record };
  }

  await writeJsonAtomic(itemPath, record);
  await writePutItemAudit(root, "ai", "auto_apply", previous ?? null, record);
  return { status: "applied", record };
}

export async function listItems(
  root: string,
  includeProposals: boolean,
): Promise<{ canonical: ScheduleItem[]; pending: PendingItem[] }> {
  const canonical = (await readJsonDirectory(join(root, "items"))).map(
    (document) => itemSchema.parse(document),
  );
  if (!includeProposals) {
    return { canonical, pending: [] };
  }

  const proposals = (await readJsonDirectory(join(root, "proposals"))).map(
    (document) => proposalSchema.parse(document),
  );
  const pending = proposals.flatMap((proposal: Proposal) =>
    proposal.operations
      .filter((operation) => operation.state === "pending")
      .map((operation) => ({
        proposalId: proposal.id,
        operationId: operation.id,
        record: operation.record,
      })),
  );
  return { canonical, pending };
}

export async function approveProposalOperation(
  root: string,
  proposalId: string,
  operationId: string,
): Promise<{ proposalId: string; operationId: string; record: ScheduleItem }> {
  const proposalPath = join(root, "proposals", `${proposalId}.json`);
  const proposal = proposalSchema.parse(await readJson(proposalPath));
  const operation = proposal.operations.find(
    (candidate) => candidate.id === operationId,
  );
  if (!operation) {
    throw new Error(`proposal operation not found: ${operationId}`);
  }
  if (operation.state !== "pending") {
    throw new Error(`proposal operation is not pending: ${operationId}`);
  }

  const itemPath = join(root, "items", `${operation.record.id}.json`);
  const currentDocument = await readJsonIfExists(itemPath);
  const current = currentDocument ? itemSchema.parse(currentDocument) : null;
  const currentVersion = current?.version ?? null;
  if (currentVersion !== operation.baseVersion) {
    throw new Error(
      `version conflict for ${operation.record.id}: expected ${String(operation.baseVersion)}, found ${String(currentVersion)}`,
    );
  }

  await writeJsonAtomic(itemPath, operation.record);
  await writePutItemAudit(
    root,
    "ai",
    "manual_each",
    current,
    operation.record,
  );

  const operations = proposal.operations.map((candidate) =>
    candidate.id === operationId
      ? { ...candidate, state: "applied" as const }
      : candidate,
  );
  const updatedProposal = proposalSchema.parse({
    ...proposal,
    state: operations.every((candidate) => candidate.state === "applied")
      ? "applied"
      : "partially_applied",
    operations,
    updatedAt: new Date().toISOString(),
  });
  await writeJsonAtomic(proposalPath, updatedProposal);

  return { proposalId, operationId, record: operation.record };
}

export async function setAiWritePolicy(
  root: string,
  mode: unknown,
): Promise<Workspace> {
  const workspacePath = join(root, "workspace.json");
  const workspace = workspaceSchema.parse(await readJson(workspacePath));
  const updatedWorkspace = workspaceSchema.parse({
    ...workspace,
    aiWritePolicy: aiWritePolicySchema.parse(mode),
    version: workspace.version + 1,
    updatedAt: new Date().toISOString(),
  });
  await writeJsonAtomic(workspacePath, updatedWorkspace);
  return updatedWorkspace;
}

const projectColors: ProjectColorToken[] = [
  "blue",
  "green",
  "purple",
  "orange",
  "pink",
  "teal",
];

function nextProjectColor(existing: Project[]): ProjectColorToken {
  return projectColors[existing.length % projectColors.length] ?? "blue";
}

function slugifyTitle(title: string): string {
  return title
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 40);
}

export async function listProjects(root: string): Promise<Project[]> {
  return (await readJsonDirectory(join(root, "projects"))).map((document) =>
    projectSchema.parse(document),
  );
}

const rawIdPattern = /^[A-Za-z0-9][A-Za-z0-9_-]*$/;

export async function getItem(root: string, id: string): Promise<ScheduleItem | null> {
  if (!rawIdPattern.test(id)) return null;
  const document = await readJsonIfExists(join(root, "items", `${id}.json`));
  return document ? itemSchema.parse(document) : null;
}

export async function deleteItem(
  root: string,
  id: string,
  expectedVersion?: number,
): Promise<boolean> {
  if (!rawIdPattern.test(id)) return false;
  // P8: the comparison reads the item file inside the queued op, so a delete
  // carrying a stale expectedVersion is rejected before anything is unlinked.
  if (expectedVersion !== undefined) {
    const document = await readJsonIfExists(join(root, "items", `${id}.json`));
    if (document) {
      assertExpectedVersion(id, itemSchema.parse(document).version, expectedVersion);
    }
  }
  try {
    await unlink(join(root, "items", `${id}.json`));
    return true;
  } catch (error: unknown) {
    if (error instanceof Error && "code" in error && error.code === "ENOENT") {
      return false;
    }
    throw error;
  }
}

async function readWorkspaceFile(root: string): Promise<Workspace> {
  return workspaceSchema.parse(await readJson(join(root, "workspace.json")));
}

async function writeWorkspaceFile(
  root: string,
  workspace: Workspace,
  updatedAt: Date = new Date(),
): Promise<Workspace> {
  const updated = workspaceSchema.parse({
    ...workspace,
    version: workspace.version + 1,
    updatedAt: updatedAt.toISOString(),
  });
  await writeJsonAtomic(join(root, "workspace.json"), updated);
  return updated;
}

// Wall-clock elapsed seconds: paused sessions only carry their folded base.
// The running segment clamps at zero so clock skew (now before startedAt)
// can never produce a negative credit.
function elapsedSeconds(timer: ActiveTimer, now: Date): number {
  const running = timer.paused
    ? 0
    : Math.max(0, Math.floor((now.getTime() - new Date(timer.startedAt).getTime()) / 1000));
  return timer.elapsedBeforePauseSeconds + running;
}

// Session writes are time facts: credit whole elapsed minutes onto the item
// with a normal version + 1 / updatedAt rewrite (mirrors the deleteStage
// cascade), never through the proposal/undo seam.
async function creditActiveTimer(
  root: string,
  workspace: Workspace,
  now: Date,
): Promise<void> {
  const timer = workspace.activeTimer;
  if (!timer) {
    return;
  }
  const minutes = Math.floor(elapsedSeconds(timer, now) / 60);
  const itemPath = join(root, "items", `${timer.itemId}.json`);
  const document = await readJsonIfExists(itemPath);
  if (!document) {
    // The item may be gone (deleted chip, deleted project cascade): skip the
    // credit but never wedge the session — the caller still stops/starts.
    return;
  }
  const item = itemSchema.parse(document);
  const updated = itemSchema.parse({
    ...item,
    actualMinutes: (item.actualMinutes ?? 0) + minutes,
    version: item.version + 1,
    updatedAt: now.toISOString(),
  });
  await writeJsonAtomic(itemPath, updated);
}

export async function startTimer(
  root: string,
  itemId: string,
  mode: TimerMode,
  now: Date,
): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  const item = await getItem(root, itemId);
  if (!item) {
    throw new Error(`item not found: ${itemId}`);
  }
  // Single timer: a running session (even on the same item) is credited
  // before the new one starts fresh.
  await creditActiveTimer(root, workspace, now);
  return writeWorkspaceFile(
    root,
    {
      ...workspace,
      activeTimer: activeTimerSchema.parse({
        itemId,
        mode,
        startedAt: now.toISOString(),
        elapsedBeforePauseSeconds: 0,
        paused: false,
      }),
    },
    now,
  );
}

export async function pauseTimer(root: string, now: Date): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  const timer = workspace.activeTimer;
  if (!timer) {
    throw new Error("no active timer");
  }
  if (timer.paused) {
    throw new Error("timer is already paused");
  }
  return writeWorkspaceFile(
    root,
    {
      ...workspace,
      activeTimer: {
        ...timer,
        startedAt: now.toISOString(),
        elapsedBeforePauseSeconds: elapsedSeconds(timer, now),
        paused: true,
      },
    },
    now,
  );
}

export async function resumeTimer(root: string, now: Date): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  const timer = workspace.activeTimer;
  if (!timer) {
    throw new Error("no active timer");
  }
  if (!timer.paused) {
    throw new Error("timer is not paused");
  }
  return writeWorkspaceFile(
    root,
    {
      ...workspace,
      activeTimer: { ...timer, startedAt: now.toISOString(), paused: false },
    },
    now,
  );
}

export async function stopTimer(root: string, now: Date): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  if (!workspace.activeTimer) {
    throw new Error("no active timer");
  }
  await creditActiveTimer(root, workspace, now);
  const { activeTimer: _cleared, ...rest } = workspace;
  return writeWorkspaceFile(root, rest, now);
}

/**
 * Read-only view of the active session (006.4a): null when none. Exists so
 * the stop route can read the session through the service surface (to echo
 * the credited item) instead of hand-parsing workspace.json; validation and
 * error behavior are exactly readWorkspaceFile's.
 */
export async function getActiveTimer(root: string): Promise<ActiveTimer | null> {
  const workspace = await readWorkspaceFile(root);
  return workspace.activeTimer ?? null;
}

export async function getDailyCapacityMinutes(root: string): Promise<number> {
  const workspace = await readWorkspaceFile(root);
  // Service-layer default for legacy workspaces without the optional field.
  return workspace.dailyCapacityMinutes ?? DEFAULT_DAILY_CAPACITY_MINUTES;
}

// Mirrors setAiWritePolicy: writeWorkspaceFile re-parses with workspaceSchema,
// so a non-positive or non-integer value throws ZodError before any write.
export async function setDailyCapacityMinutes(
  root: string,
  minutes: number,
): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  return writeWorkspaceFile(root, {
    ...workspace,
    dailyCapacityMinutes: minutes,
  });
}

/**
 * 010.1: the workspace's week start becomes writable, so the Sunday week start
 * that 008.2 and 009 made correct can actually be produced. The value arrives
 * untyped from the HTTP boundary, so it is validated here — the same shape as
 * `setAiWritePolicy`. An invalid value throws before any write, so the
 * canonical file is untouched when the write is rejected.
 */
export async function setWeekStart(
  root: string,
  weekStart: unknown,
): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  return writeWorkspaceFile(root, {
    ...workspace,
    weekStart: weekStartSchema.parse(weekStart),
  });
}

/**
 * 012.1: the ONE explicit action that turns the team dimension on. It writes
 * the first member (the name the human typed, `role: admin`) and seeds the
 * four default stages in ONE pass — the workspace version moves by exactly
 * +1, and both facts land in the same write.
 *
 * It is IDEMPOTENT: a workspace where the dimension is already on is a NO-OP
 * — no write, no version bump. Nothing else in the app turns the dimension
 * on; opening a workspace never writes.
 */
export async function enableTeamDimension(
  root: string,
  memberName: string,
): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  if ((workspace.members?.length ?? 0) > 0) {
    return workspace;
  }
  const member = memberSchema.parse({
    id: `m-${randomUUID().slice(0, 8)}`,
    name: z.string().trim().min(1).parse(memberName),
    role: "admin",
    agent: false,
  });
  const stages = seedDefaultStages(workspace.stages ?? []);
  return writeWorkspaceFile(root, { ...workspace, members: [member], stages });
}

/**
 * 012.1: add a member. The id is generated (`m-<uuid8>`) unless one is
 * given, and a member id must be UNIQUE within its workspace — the rule
 * lives in the schema, so a duplicate id fails the parse and nothing is
 * written.
 *
 * The parameter is named `memberInput` — it is the member-INPUT boundary: it
 * carries the values the CALLER wants persisted, so reading a field from it
 * is the STORE side. The negative scan
 * (tests/harness/team-dimension-not-enforced.test.ts) allow-lists that ONE
 * symbol and forbids every other named read of a member's `role` or `agent`,
 * including a destructuring read.
 */
export async function addMember(
  root: string,
  memberInput: { id?: string; name: string; role: MemberRole; agent?: boolean },
): Promise<Member> {
  const workspace = await readWorkspaceFile(root);
  const members = workspace.members ?? [];
  const { id, name, role, agent } = memberInput;
  const member = memberSchema.parse({
    id: id ?? `m-${randomUUID().slice(0, 8)}`,
    name,
    role,
    ...(agent !== undefined ? { agent } : {}),
  });
  await writeWorkspaceFile(root, { ...workspace, members: [...members, member] });
  return member;
}

/**
 * 012.1: remove a member. Removing the LAST member returns the workspace to
 * "off": the `members` field is GONE, not an empty array — the same state a
 * workspace that never turned the dimension on has. The seeded stages are
 * left alone; a stage is removed with the existing `deleteStage`.
 */
export async function removeMember(root: string, id: string): Promise<void> {
  const workspace = await readWorkspaceFile(root);
  const members = workspace.members ?? [];
  if (!members.some((member) => member.id === id)) {
    throw new Error(`member not found: ${id}`);
  }
  const remaining = members.filter((member) => member.id !== id);
  if (remaining.length === 0) {
    const { members: _cleared, ...rest } = workspace;
    await writeWorkspaceFile(root, rest);
    return;
  }
  await writeWorkspaceFile(root, { ...workspace, members: remaining });
}

/**
 * 012.1: replace the workspace's member list. An empty list removes the
 * `members` field entirely (the dimension is off); a list with a duplicate id
 * is rejected by the schema and nothing is written.
 */
export async function setMembers(root: string, members: unknown): Promise<Workspace> {
  const workspace = await readWorkspaceFile(root);
  const parsed = membersSchema.parse(members);
  if (parsed.length === 0) {
    const { members: _cleared, ...rest } = workspace;
    return writeWorkspaceFile(root, rest);
  }
  return writeWorkspaceFile(root, { ...workspace, members: parsed });
}

export async function listStages(root: string): Promise<Stage[]> {
  const workspace = await readWorkspaceFile(root);
  return workspace.stages ?? [];
}

export async function addStage(
  root: string,
  input: { id?: string; title: string; colorToken: StageColorToken; wipLimit?: number },
): Promise<Stage> {
  const workspace = await readWorkspaceFile(root);
  const stages = workspace.stages ?? [];
  let id = input.id ?? slugifyTitle(input.title);
  const existingById = stages.find((stage) => stage.id === id);
  // Mirrors putProject: an explicit id always wins; a generated slug that is
  // empty (non-Latin titles) or collides with a different title falls back.
  if (!input.id && (!id || (existingById && existingById.title !== input.title))) {
    id = `s-${randomUUID().slice(0, 8)}`;
  }
  // 013.2: an explicit id that hits an EXISTING stage replaces the whole stage
  // object, so a field this call does not name used to be dropped silently.
  // The replaced stage carries its own `wipLimit` forward unless the caller
  // names one — the same "carry every field the patch does not mention" rule
  // the item route follows. Omitting it is what the undo-restore path needs:
  // a delete removes the stage, so the restore names the limit explicitly.
  const replaced = stages.find((candidate) => candidate.id === id);
  const wipLimit = input.wipLimit !== undefined ? input.wipLimit : replaced?.wipLimit;
  const stage = stageSchema.parse({
    id,
    title: input.title,
    colorToken: input.colorToken,
    ...(wipLimit !== undefined ? { wipLimit } : {}),
  });
  const replacedSome = stages.some((candidate) => candidate.id === stage.id);
  const nextStages = replacedSome
    ? stages.map((candidate) => (candidate.id === stage.id ? stage : candidate))
    : [...stages, stage];
  await writeWorkspaceFile(root, { ...workspace, stages: nextStages });
  return stage;
}

/**
 * 013.2: set or CLEAR a stage's WIP limit. `null` removes the field entirely —
 * the state a workspace that never set a limit is in — so the board renders
 * exactly as 013.1 rendered. Every other stage field is carried forward, and
 * the schema's rule (a positive integer) is the only validation.
 */
export async function setStageWipLimit(
  root: string,
  id: string,
  wipLimit: number | null,
): Promise<Stage> {
  const workspace = await readWorkspaceFile(root);
  const stages = workspace.stages ?? [];
  const existing = stages.find((stage) => stage.id === id);
  if (!existing) {
    throw new Error(`stage not found: ${id}`);
  }
  const next =
    wipLimit === null
      ? stageSchema.parse(removeOptionalField(existing, "wipLimit"))
      : stageSchema.parse({ ...existing, wipLimit });
  await writeWorkspaceFile(root, {
    ...workspace,
    stages: stages.map((stage) => (stage.id === id ? next : stage)),
  });
  return next;
}

/** Drop one optional field, keeping the object's own type. */
function removeOptionalField<T extends object, K extends keyof T>(value: T, key: K): Omit<T, K> {
  const { [key]: _removed, ...rest } = value;
  return rest;
}

export async function renameStage(
  root: string,
  id: string,
  title: string,
): Promise<Stage> {
  const workspace = await readWorkspaceFile(root);
  const stages = workspace.stages ?? [];
  const index = stages.findIndex((stage) => stage.id === id);
  const existing = stages[index];
  if (!existing) {
    throw new Error(`stage not found: ${id}`);
  }
  const renamed = stageSchema.parse({ ...existing, title });
  const nextStages = stages.map((stage) => (stage.id === id ? renamed : stage));
  await writeWorkspaceFile(root, { ...workspace, stages: nextStages });
  return renamed;
}

export async function recolorStage(
  root: string,
  id: string,
  colorToken: StageColorToken,
): Promise<Stage> {
  const workspace = await readWorkspaceFile(root);
  const stages = workspace.stages ?? [];
  const existing = stages.find((stage) => stage.id === id);
  if (!existing) {
    throw new Error(`stage not found: ${id}`);
  }
  const recolored = stageSchema.parse({ ...existing, colorToken });
  const nextStages = stages.map((stage) => (stage.id === id ? recolored : stage));
  await writeWorkspaceFile(root, { ...workspace, stages: nextStages });
  return recolored;
}

export async function moveStage(
  root: string,
  id: string,
  direction: "up" | "down",
): Promise<Stage[]> {
  const workspace = await readWorkspaceFile(root);
  const stages = workspace.stages ?? [];
  const index = stages.findIndex((stage) => stage.id === id);
  if (index === -1) {
    throw new Error(`stage not found: ${id}`);
  }
  const target = direction === "up" ? index - 1 : index + 1;
  // Moving past either edge is a no-op: no write, no version bump.
  if (target < 0 || target >= stages.length) {
    return stages;
  }
  const nextStages = [...stages];
  const current = nextStages[index];
  const neighbour = nextStages[target];
  if (!current || !neighbour) {
    return stages;
  }
  nextStages[index] = neighbour;
  nextStages[target] = current;
  await writeWorkspaceFile(root, { ...workspace, stages: nextStages });
  return nextStages;
}

export async function deleteStage(root: string, id: string): Promise<void> {
  const workspace = await readWorkspaceFile(root);
  const stages = workspace.stages ?? [];
  if (!stages.some((stage) => stage.id === id)) {
    throw new Error(`stage not found: ${id}`);
  }
  // Cascade: clear stageId on every referencing item with a normal
  // version + 1 / updatedAt rewrite.
  const items = (await readJsonDirectory(join(root, "items"))).map((document) =>
    itemSchema.parse(document),
  );
  for (const item of items) {
    if (item.stageId !== id) {
      continue;
    }
    const { stageId: _cleared, ...rest } = item;
    const updated = itemSchema.parse({
      ...rest,
      version: item.version + 1,
      updatedAt: new Date().toISOString(),
    });
    await writeJsonAtomic(join(root, "items", `${item.id}.json`), updated);
  }
  await writeWorkspaceFile(root, {
    ...workspace,
    stages: stages.filter((stage) => stage.id !== id),
  });
}

export async function deleteProject(root: string, id: string): Promise<boolean> {
  if (!rawIdPattern.test(id)) return false;
  try {
    await unlink(join(root, "projects", `${id}.json`));
  } catch (error: unknown) {
    if (error instanceof Error && "code" in error && error.code === "ENOENT") {
      return false;
    }
    throw error;
  }
  // Cascade: remove every item of the project (dated and undated alike).
  const items = (await readJsonDirectory(join(root, "items"))).map((document) =>
    itemSchema.parse(document),
  );
  for (const item of items) {
    if (item.projectId !== id) continue;
    try {
      await unlink(join(root, "items", `${item.id}.json`));
    } catch (error: unknown) {
      if (!(error instanceof Error && "code" in error && error.code === "ENOENT")) {
        throw error;
      }
    }
  }
  return true;
}

export async function putProject(  root: string,
  input: { id?: string; title: string; colorToken?: ProjectColorToken },
): Promise<Project> {
  const projects = await listProjects(root);
  let id = input.id ?? slugifyTitle(input.title);
  const existingById = projects.find((p) => p.id === id);
  // An explicit id always wins. Otherwise fall back to a generated id when the
  // slug is empty (non-Latin titles) or would overwrite a different project.
  if (!input.id && (!id || (existingById && existingById.title !== input.title))) {
    id = `p-${randomUUID().slice(0, 8)}`;
  }
  const existingPath = join(root, "projects", `${id}.json`);
  const existingDocument = await readJsonIfExists(existingPath);
  const previous = existingDocument ? projectSchema.parse(existingDocument) : undefined;
  const timestamp = new Date().toISOString();
  const record = projectSchema.parse({
    schemaVersion: 1,
    id,
    title: input.title,
    colorToken: input.colorToken ?? nextProjectColor(projects),
    version: previous ? previous.version + 1 : 1,
    createdAt: previous?.createdAt ?? timestamp,
    updatedAt: timestamp,
  });
  await writeJsonAtomic(existingPath, record);
  return record;
}

const undoDepth = 50;
const journalPath = (root: string): string => join(root, "undo", "journal.json");
const changeSchema = z.object({ path: z.string(), before: z.unknown(), after: z.unknown() });
const recordSchema = z.object({
  op: z.string(),
  ids: z.array(z.string()),
  changes: z.array(changeSchema),
  backupDir: z.string().optional(),
  backupsRoot: z.string().optional(),
  data: z.unknown(),
});
const journalSchema = z.object({ undo: z.array(recordSchema), redo: z.array(recordSchema) });

type Change = z.infer<typeof changeSchema>;
const recorder = new AsyncLocalStorage<{ root: string; changes: Change[] }>();
const queues = new Map<string, Promise<unknown>>();

/** 同一 root 的写与 undo/redo 串行：每次已提交写各留一条记录，journal 读改写不丢更新。 */
function serialize<T>(root: string, task: () => Promise<T>): Promise<T> {
  const previous = queues.get(root) ?? Promise.resolve();
  const next = previous.then(task, task);
  const tail = next.then(
    () => undefined,
    () => undefined,
  );
  queues.set(root, tail);
  void tail.then(() => {
    if (queues.get(root) === tail) {
      queues.delete(root);
    }
  });
  return next;
}

async function writeJsonAtomic(path: string, value: unknown): Promise<void> {
  const context = recorder.getStore();
  if (context) {
    context.changes.push({
      path: relative(context.root, path),
      before: (await readJsonIfExists(path)) ?? null,
      after: value,
    });
  }
  await writeJsonRaw(path, value);
}

async function unlink(path: string): Promise<void> {
  const context = recorder.getStore();
  if (context) {
    context.changes.push({
      path: relative(context.root, path),
      before: (await readJsonIfExists(path)) ?? null,
      after: null,
    });
  }
  await unlinkRaw(path);
}

async function readJournal(root: string): Promise<z.infer<typeof journalSchema>> {
  return journalSchema.parse((await readJsonIfExists(journalPath(root))) ?? { undo: [], redo: [] });
}

async function replay(
  root: string,
  record: z.infer<typeof recordSchema>,
  side: "before" | "after",
): Promise<void> {
  if (record.backupDir) {
    if (side === "after") {
      await importWorkspace(root, record.data, record.backupsRoot as string);
      return;
    }
    for (const name of ["workspace.json", "projects", "items"]) {
      await rm(join(root, name), { recursive: true, force: true });
      await cp(join(record.backupDir, name), join(root, name), { recursive: true });
    }
    return;
  }
  const changes = side === "before" ? [...record.changes].reverse() : record.changes;
  for (const change of changes) {
    const value = change[side];
    if (value === null) {
      await rm(join(root, change.path), { force: true });
    } else {
      await writeJsonRaw(join(root, change.path), value);
    }
  }
}

function stageIds(change: z.infer<typeof changeSchema>): string[] {
  const before = (change.before as { stages?: Stage[] } | null)?.stages ?? [];
  const after = (change.after as { stages?: Stage[] } | null)?.stages ?? [];
  const at = (stages: Stage[], id: string): unknown => [
    stages.findIndex((stage) => stage.id === id),
    stages.find((stage) => stage.id === id),
  ];
  return [...new Set([...before, ...after].map((stage) => stage.id))].filter(
    (id) => JSON.stringify(at(before, id)) !== JSON.stringify(at(after, id)),
  );
}

/** P8：错误可带 `field` / `details`，供适配层组装 11 契约 §2.1 的双形状错误信封。 */
export interface ScheduleErrorMeta {
  field?: string;
  details?: Record<string, unknown>;
}

export class ScheduleError extends Error {
  constructor(
    readonly code: string,
    message: string,
    options?: ErrorOptions,
    readonly meta?: ScheduleErrorMeta,
  ) {
    super(message, options);
  }
}

const WRITES: Record<string, (root: string, args: any[]) => Promise<unknown>> = {
  put_item: (root, [input, expectedVersion]) => putItem(root, "human", input, expectedVersion),
  delete_item: (root, [id, expectedVersion]) => deleteItem(root, id, expectedVersion),
  put_project: (root, [input]) => putProject(root, input),
  delete_project: (root, [id]) => deleteProject(root, id),
  add_stage: (root, [input]) => addStage(root, input),
  set_stage_wip_limit: (root, [id, wipLimit]) => setStageWipLimit(root, id, wipLimit),
  rename_stage: (root, [id, title]) => renameStage(root, id, title),
  recolor_stage: (root, [id, colorToken]) => recolorStage(root, id, colorToken),
  move_stage: (root, [id, direction]) => moveStage(root, id, direction),
  delete_stage: (root, [id]) => deleteStage(root, id),
  set_daily_capacity_minutes: (root, [minutes]) => setDailyCapacityMinutes(root, minutes),
  set_week_start: (root, [weekStart]) => setWeekStart(root, weekStart),
  enable_team_dimension: (root, [name]) => enableTeamDimension(root, name),
  add_member: (root, [input]) => addMember(root, input),
  remove_member: (root, [id]) => removeMember(root, id),
  set_members: (root, [members]) => setMembers(root, members),
  start_timer: (root, [itemId, mode, now]) => startTimer(root, itemId, mode, now),
  pause_timer: (root, [now]) => pauseTimer(root, now),
  resume_timer: (root, [now]) => resumeTimer(root, now),
  stop_timer: (root, [now]) => stopTimer(root, now),
  import_workspace: (root, [data, backupsRoot]) => importWorkspace(root, data, backupsRoot),
};

export function commitWrite(
  root: string,
  op: string,
  args: any[],
): Promise<{ result: unknown; committed: boolean }> {
  return serialize(root, () => commit(root, op, args));
}

async function commit(
  root: string,
  op: string,
  args: any[],
): Promise<{ result: unknown; committed: boolean }> {
  const run = WRITES[op];
  if (!run) {
    throw new Error(`unknown write op: ${op}`);
  }
  const context = { root, changes: [] as Change[] };
  const result = await recorder.run(context, () => run(root, args));
  const changes = context.changes.filter(
    (change) => JSON.stringify(change.before) !== JSON.stringify(change.after),
  );
  const isImport = op === "import_workspace";
  if (changes.length === 0 && !isImport) {
    return { result, committed: false };
  }
  const journal = await readJournal(root);
  journal.undo.push(
    isImport
      ? {
          op,
          ids: [...(args[0].projects ?? []), ...(args[0].items ?? [])].map(
            (entry: { id: string }) => entry.id,
          ),
          changes: [],
          backupDir: (result as { backupDir: string }).backupDir,
          backupsRoot: args[1],
          data: args[0],
        }
      : {
          op,
          ids: changes.flatMap((change) => [basename(change.path, ".json"), ...stageIds(change)]),
          changes,
          data: null,
        },
  );
  if (journal.undo.length > undoDepth) {
    journal.undo.shift();
  }
  journal.redo = [];
  await writeJsonRaw(journalPath(root), journal);
  return { result, committed: true };
}

export function undo(root: string): Promise<{ op: string; ids: string[] }> {
  return serialize(root, () => undoNow(root));
}

async function undoNow(root: string): Promise<{ op: string; ids: string[] }> {
  const journal = await readJournal(root);
  const record = journal.undo.pop();
  if (!record) {
    throw new ScheduleError("SCHEDULE_NOTHING_TO_UNDO", "nothing to undo");
  }
  await replay(root, record, "before").catch((cause: unknown) => {
    throw new ScheduleError("SCHEDULE_UNDO_FAILED", "undo stopped midway", { cause });
  });
  journal.redo.push(record);
  await writeJsonRaw(journalPath(root), journal);
  return { op: record.op, ids: record.ids };
}

export function redo(root: string): Promise<{ op: string; ids: string[] }> {
  return serialize(root, () => redoNow(root));
}

async function redoNow(root: string): Promise<{ op: string; ids: string[] }> {
  const journal = await readJournal(root);
  const record = journal.redo.pop();
  if (!record) {
    throw new ScheduleError("SCHEDULE_NOTHING_TO_REDO", "nothing to redo");
  }
  await replay(root, record, "after").catch((cause: unknown) => {
    throw new ScheduleError("SCHEDULE_REDO_FAILED", "redo stopped midway", { cause });
  });
  journal.undo.push(record);
  await writeJsonRaw(journalPath(root), journal);
  return { op: record.op, ids: record.ids };
}
