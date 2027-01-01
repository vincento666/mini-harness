import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  ensureWorkspaceDirectories,
  readJson,
  setWeekStart,
  workspaceSchema,
  writeJsonAtomic,
  type Workspace,
} from "@schedule-workbench/core";

// The workspace write stamps `updatedAt` with MILLISECOND resolution, so a
// pin that claims "the timestamp moved" races the wall clock: two writes can
// land in the same millisecond and produce the identical string. Measured on
// this machine, 20–31 of 40 iterations on a warm process collided (the rate
// moves with load), so the pin would fail for a reason that has nothing to do
// with the behavior under test. The clock is therefore frozen here — only
// `Date` is faked, so the timers and the file writes stay real — and the
// write is moved to a known later instant. This is the same PRACTICE
// `tests/core/timer.test.ts` uses for its timestamp pins — a fixed, asserted
// instant instead of a wall-clock comparison — with a different mechanism:
// `timer.test.ts` injects the instant into the timer API, while the workspace
// setter stamps `new Date()` itself, so the clock is frozen here instead.
const T0 = new Date("2026-08-28T10:00:00.000Z");
const T1 = new Date(T0.getTime() + 1_000);

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(T0);
});

afterEach(() => {
  vi.useRealTimers();
});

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

test("setWeekStart persists the week start with a version bump and an updated timestamp", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-week-start-"));
  const workspace = await initWorkspace(root);

  vi.setSystemTime(T1);
  const updated = await setWeekStart(root, "sunday");

  expect(updated.weekStart).toBe("sunday");
  expect(updated.version).toBe(workspace.version + 1);
  expect(updated.updatedAt).toBe(T1.toISOString());
  expect(updated.updatedAt).not.toBe(workspace.updatedAt);
  const persisted = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );
  expect(persisted.weekStart).toBe("sunday");
  expect(persisted.version).toBe(workspace.version + 1);
  expect(persisted.updatedAt).toBe(T1.toISOString());
});

test("setWeekStart rejects an invalid week start and leaves the file untouched", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-week-start-"));
  const workspace = await initWorkspace(root);

  vi.setSystemTime(T1);
  // The value arrives untyped from the HTTP boundary, so the service validates
  // it — the same shape as setAiWritePolicy.
  await expect(setWeekStart(root, "saturday")).rejects.toThrow();

  // A rejected write leaves the canonical file untouched: same value, same
  // version, same timestamp.
  const persisted = workspaceSchema.parse(
    await readJson(join(root, "workspace.json")),
  );
  expect(persisted.weekStart).toBe("monday");
  expect(persisted.version).toBe(workspace.version);
  expect(persisted.updatedAt).toBe(workspace.updatedAt);
});

test("setWeekStart preserves an active timer", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-week-start-"));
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

  vi.setSystemTime(T1);
  const updated = await setWeekStart(root, "sunday");

  expect(updated.activeTimer).toEqual(activeTimer);
  expect(updated.weekStart).toBe("sunday");
});
