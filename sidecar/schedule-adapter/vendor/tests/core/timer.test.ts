import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  deleteItem,
  ensureWorkspaceDirectories,
  getActiveTimer,
  getItem,
  pauseTimer,
  putItem,
  readJson,
  resumeTimer,
  startTimer,
  stopTimer,
  workspaceSchema,
  writeJsonAtomic,
  type Workspace,
} from "@schedule-workbench/core";

const T0 = new Date("2026-08-28T10:00:00.000Z");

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

async function putHumanItem(
  root: string,
  input: { id: string; title: string; kind: "milestone" | "task" | "time_block"; plainDate?: string },
) {
  const result = await putItem(root, "human", { projectId: null, ...input });
  if (result.status !== "applied") {
    throw new Error("expected human put to apply directly");
  }
  return result.record;
}

test("startTimer sets activeTimer on the workspace and bumps its version", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  const workspace = await startTimer(root, "item-a", "countup", T0);
  expect(workspace.activeTimer).toEqual({
    itemId: "item-a",
    mode: "countup",
    startedAt: T0.toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
  });
  expect(workspace.version).toBe(before.version + 1);
  expect(workspace.updatedAt).toBe(T0.toISOString());

  // Persisted to the canonical workspace.json.
  expect((await readWorkspace(root)).activeTimer).toEqual(workspace.activeTimer);
});

test("pauseTimer folds wall-clock elapsed into elapsedBeforePauseSeconds", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  await startTimer(root, "item-a", "countdown", T0);
  const paused = await pauseTimer(root, new Date(T0.getTime() + 90_000));
  expect(paused.activeTimer).toEqual({
    itemId: "item-a",
    mode: "countdown",
    startedAt: new Date(T0.getTime() + 90_000).toISOString(),
    elapsedBeforePauseSeconds: 90,
    paused: true,
  });
  expect(paused.version).toBe(before.version + 2);
  expect(paused.updatedAt).toBe(new Date(T0.getTime() + 90_000).toISOString());
});

test("resumeTimer restarts the clock from now, keeping the folded base", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  await startTimer(root, "item-a", "countup", T0);
  await pauseTimer(root, new Date(T0.getTime() + 90_000));
  const resumeAt = new Date(T0.getTime() + 900_000);
  const resumed = await resumeTimer(root, resumeAt);
  expect(resumed.activeTimer).toEqual({
    itemId: "item-a",
    mode: "countup",
    startedAt: resumeAt.toISOString(),
    elapsedBeforePauseSeconds: 90,
    paused: false,
  });
  expect(resumed.version).toBe(before.version + 3);
  expect(resumed.updatedAt).toBe(resumeAt.toISOString());
});

test("pauseTimer and resumeTimer throw with no session or the wrong state", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  // No active session.
  await expect(pauseTimer(root, T0)).rejects.toThrow(/no active timer/);
  await expect(resumeTimer(root, T0)).rejects.toThrow(/no active timer/);

  await startTimer(root, "item-a", "countup", T0);
  // Resume on a running timer; double pause.
  await expect(resumeTimer(root, T0)).rejects.toThrow(/not paused/);
  await pauseTimer(root, new Date(T0.getTime() + 60_000));
  await expect(pauseTimer(root, new Date(T0.getTime() + 120_000))).rejects.toThrow(
    /already paused/,
  );

  // Rejected mutations must not bump the workspace version.
  expect((await readWorkspace(root)).version).toBe(before.version + 2);
});

test("stopTimer credits whole elapsed minutes to the item and clears the session", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  const item = await putHumanItem(root, {
    id: "item-a",
    title: "Focus block",
    kind: "time_block",
    plainDate: "2026-08-28",
  });

  await startTimer(root, "item-a", "pomodoro", T0);
  await pauseTimer(root, new Date(T0.getTime() + 90_000));
  const resumeAt = new Date(T0.getTime() + 900_000);
  await resumeTimer(root, resumeAt);
  // Wall clock: 90s before pause + 150s after resume = 240s -> 4 minutes.
  const stopAt = new Date(resumeAt.getTime() + 150_000);
  const stopped = await stopTimer(root, stopAt);

  expect(stopped.activeTimer).toBeUndefined();
  expect(stopped.version).toBe(before.version + 4);
  expect(stopped.updatedAt).toBe(stopAt.toISOString());
  expect((await readWorkspace(root)).activeTimer).toBeUndefined();

  const credited = await getItem(root, "item-a");
  expect(credited?.actualMinutes).toBe(4);
  expect(credited?.version).toBe(item.version + 1);
  expect(credited?.updatedAt).toBe(stopAt.toISOString());

  await expect(stopTimer(root, stopAt)).rejects.toThrow(/no active timer/);
});

test("startTimer on item B credits the running session on item A first", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  const itemA = await putHumanItem(root, { id: "item-a", title: "Draft", kind: "task" });
  const itemB = await putHumanItem(root, {
    id: "item-b",
    title: "Review",
    kind: "milestone",
    plainDate: "2026-08-28",
  });

  await startTimer(root, "item-a", "countdown", T0);
  // 125 seconds on A -> 2 whole minutes credited before B starts.
  const switchAt = new Date(T0.getTime() + 125_000);
  const workspace = await startTimer(root, "item-b", "countup", switchAt);

  const creditedA = await getItem(root, "item-a");
  expect(creditedA?.actualMinutes).toBe(2);
  expect(creditedA?.version).toBe(itemA.version + 1);

  expect(workspace.activeTimer).toEqual({
    itemId: "item-b",
    mode: "countup",
    startedAt: switchAt.toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
  });
  expect(workspace.version).toBe(before.version + 2);

  // B itself is untouched until its own session is credited.
  expect((await getItem(root, "item-b"))?.version).toBe(itemB.version);
});

test("startTimer on the same item credits and restarts the session fresh", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  await initWorkspace(root);
  const item = await putHumanItem(root, { id: "item-a", title: "Draft", kind: "task" });

  await startTimer(root, "item-a", "countup", T0);
  await pauseTimer(root, new Date(T0.getTime() + 30_000));
  // 30s folded while paused; restart at a later wall-clock moment credits 0
  // whole minutes but still rewrites the item as a time fact.
  const restartAt = new Date(T0.getTime() + 600_000);
  const workspace = await startTimer(root, "item-a", "pomodoro", restartAt);

  const credited = await getItem(root, "item-a");
  expect(credited?.actualMinutes).toBe(0);
  expect(credited?.version).toBe(item.version + 1);
  expect(credited?.updatedAt).toBe(restartAt.toISOString());

  expect(workspace.activeTimer).toEqual({
    itemId: "item-a",
    mode: "pomodoro",
    startedAt: restartAt.toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
  });
});

test("startTimer throws for an unknown itemId and leaves state unchanged", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Draft", kind: "task" });

  await expect(startTimer(root, "missing", "countup", T0)).rejects.toThrow(
    /item not found: missing/,
  );
  const workspace = await readWorkspace(root);
  expect(workspace.activeTimer).toBeUndefined();
  expect(workspace.version).toBe(before.version);
});

// 005.7 repair (maintainability H1): deleting the timer's item must not wedge
// the session — the credit is skipped but stopTimer still clears activeTimer.
test("stopTimer clears the session when the timer's item was deleted", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  await startTimer(root, "item-a", "countup", T0);
  expect(await deleteItem(root, "item-a")).toBe(true);

  const stopAt = new Date(T0.getTime() + 125_000);
  const stopped = await stopTimer(root, stopAt);
  expect(stopped.activeTimer).toBeUndefined();
  expect(stopped.version).toBe(before.version + 2);
  expect(stopped.updatedAt).toBe(stopAt.toISOString());
  expect((await readWorkspace(root)).activeTimer).toBeUndefined();
  // The deleted item stays deleted: no resurrected credit file.
  expect(await getItem(root, "item-a")).toBeNull();
});

// Same wedge through the transfer path: starting on B while A was deleted
// must skip A's credit and still start the new session.
test("startTimer on item B proceeds when the running session's item A was deleted", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  const before = await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Draft", kind: "task" });
  await putHumanItem(root, { id: "item-b", title: "Review", kind: "task" });

  await startTimer(root, "item-a", "countdown", T0);
  expect(await deleteItem(root, "item-a")).toBe(true);

  const switchAt = new Date(T0.getTime() + 125_000);
  const workspace = await startTimer(root, "item-b", "countup", switchAt);
  expect(workspace.activeTimer).toEqual({
    itemId: "item-b",
    mode: "countup",
    startedAt: switchAt.toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
  });
  expect(workspace.version).toBe(before.version + 2);
  expect(await getItem(root, "item-a")).toBeNull();
});

// 005.7 repair (maintainability M2 / security LOW-1): clock skew (now before
// startedAt) clamps the running segment to zero instead of crediting negative
// minutes — mirrors the client clamp in timer-math.ts.
test("stopTimer with now before startedAt credits zero minutes", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  await initWorkspace(root);
  const item = await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  await startTimer(root, "item-a", "countup", T0);
  const skewedStop = new Date(T0.getTime() - 30_000);
  const stopped = await stopTimer(root, skewedStop);
  expect(stopped.activeTimer).toBeUndefined();

  const credited = await getItem(root, "item-a");
  expect(credited?.actualMinutes).toBe(0);
  expect(credited?.version).toBe(item.version + 1);
  expect(credited?.updatedAt).toBe(skewedStop.toISOString());
});

// 006.4a: read-only session view backing the stop route — null without a
// session, the live timer with one, and the same validation errors as the
// mutation path (the route's error shapes depend on that parity).
test("getActiveTimer returns null without a session and the timer with one", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  await initWorkspace(root);
  await putHumanItem(root, { id: "item-a", title: "Focus block", kind: "task" });

  expect(await getActiveTimer(root)).toBeNull();

  await startTimer(root, "item-a", "countup", T0);
  expect(await getActiveTimer(root)).toEqual({
    itemId: "item-a",
    mode: "countup",
    startedAt: T0.toISOString(),
    elapsedBeforePauseSeconds: 0,
    paused: false,
  });
});

test("getActiveTimer rejects a corrupt workspace.json like the mutation path", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-timer-"));
  await initWorkspace(root);
  await writeJsonAtomic(join(root, "workspace.json"), { bogus: true });

  await expect(getActiveTimer(root)).rejects.toThrow();
});
