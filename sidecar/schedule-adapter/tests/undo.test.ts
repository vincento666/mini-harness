import { mkdir, mkdtemp, readdir, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";

import {
  commitWrite,
  ensureWorkspaceDirectories,
  redo,
  undo,
  writeJsonAtomic,
} from "../vendor/core/src/index.js";

const now = new Date();
const baseWorkspace = {
  schemaVersion: 1,
  id: "default",
  name: "w",
  defaultTimeZone: "UTC",
  weekStart: "monday",
  aiWritePolicy: "manual_each",
  version: 1,
  createdAt: now.toISOString(),
  updatedAt: now.toISOString(),
};

export async function seed(): Promise<string> {
  const root = await mkdtemp(join(tmpdir(), "schedule-adapter-"));
  await ensureWorkspaceDirectories(root);
  await writeJsonAtomic(join(root, "workspace.json"), baseWorkspace);
  const setup: [string, unknown[]][] = [
    ["put_project", [{ id: "p1", title: "P1" }]],
    ["put_item", [{ id: "i1", projectId: "p1", title: "I1", kind: "task", plainDate: "2026-01-01", stageId: "s1" }]],
    ["add_stage", [{ id: "s1", title: "S1", colorToken: "blue" }]],
    ["add_stage", [{ id: "s2", title: "S2", colorToken: "green" }]],
    ["start_timer", ["i1", "countup", new Date(now.getTime() - 60_000)]],
  ];
  for (const [op, args] of setup) {
    await commitWrite(root, op, args);
  }
  return root;
}

export async function snapshot(root: string): Promise<Record<string, string>> {
  const files: Record<string, string> = {};
  for (const dir of ["", "items", "projects"]) {
    for (const name of await readdir(join(root, dir))) {
      if (name.endsWith(".json")) {
        files[`${dir}/${name}`] = await readFile(join(root, dir, name), "utf8");
      }
    }
  }
  return files;
}

export type Case = {
  op: string;
  args: unknown[] | ((root: string) => unknown[]);
  setup?: [string, unknown[]][];
};

export const cases: Case[] = [
  { op: "put_item", args: [{ id: "i2", projectId: "p1", title: "I2", kind: "task", plainDate: "2026-01-02" }] },
  { op: "delete_item", args: ["i1"] },
  { op: "put_project", args: [{ id: "p2", title: "P2" }] },
  { op: "delete_project", args: ["p1"] },
  { op: "add_stage", args: [{ id: "s3", title: "S3", colorToken: "red" }] },
  { op: "set_stage_wip_limit", args: ["s1", 3] },
  { op: "rename_stage", args: ["s1", "S1b"] },
  { op: "recolor_stage", args: ["s1", "yellow"] },
  { op: "move_stage", args: ["s1", "down"] },
  { op: "delete_stage", args: ["s1"] },
  { op: "set_daily_capacity_minutes", args: [300] },
  { op: "set_week_start", args: ["sunday"] },
  { op: "enable_team_dimension", args: ["Bob"] },
  { op: "add_member", args: [{ id: "m2", name: "Bob", role: "member" }] },
  { op: "remove_member", args: ["m1"], setup: [["add_member", [{ id: "m1", name: "Alice", role: "admin" }]]] },
  { op: "set_members", args: [[{ id: "m3", name: "C", role: "guest" }]] },
  { op: "start_timer", args: ["i1", "pomodoro", now] },
  { op: "pause_timer", args: [now] },
  { op: "resume_timer", args: [now], setup: [["pause_timer", [now]]] },
  { op: "stop_timer", args: [now] },
  { op: "import_workspace", args: (root) => [{ workspace: { ...baseWorkspace, version: 9 }, projects: [], items: [] }, join(root, "..", "backups")] },
];

for (const { op, args, setup } of cases) {
  it(`${op}：写 → undo 复原 → redo 复现`, async () => {
    const root = await seed();
    for (const [setupOp, setupArgs] of setup ?? []) {
      await commitWrite(root, setupOp, setupArgs);
    }
    const before = await snapshot(root);
    expect((await commitWrite(root, op, typeof args === "function" ? args(root) : args)).committed).toBe(true);
    const after = await snapshot(root);
    expect(after).not.toEqual(before);
    await undo(root);
    expect(await snapshot(root)).toEqual(before);
    await redo(root);
    expect(await snapshot(root)).toEqual(after);
  });
}

it("栈深度 50：第 51 次写丢弃最早一条", async () => {
  const root = await seed();
  for (let index = 0; index < 51; index += 1) {
    await commitWrite(root, "put_item", [{ id: `x${index}`, projectId: "p1", title: `X${index}`, kind: "task" }]);
  }
  const journal = JSON.parse(await readFile(join(root, "undo", "journal.json"), "utf8")) as { undo: { ids: string[] }[] };
  expect(journal.undo).toHaveLength(50);
  expect(journal.undo[0]?.ids).toEqual(["x1"]);
});

it("新写清空 redo 栈", async () => {
  const root = await seed();
  await commitWrite(root, "delete_item", ["i1"]);
  await undo(root);
  await commitWrite(root, "delete_item", ["i1"]);
  await expect(redo(root)).rejects.toThrow("nothing to redo");
});

it("无写入不产生记录：幂等 no-op 与校验失败都不落记录", async () => {
  const root = await seed();
  const journal = await readFile(join(root, "undo", "journal.json"), "utf8");
  expect((await commitWrite(root, "move_stage", ["s1", "up"])).committed).toBe(false);
  await expect(commitWrite(root, "put_item", [{ id: "bad", projectId: "p1", title: "", kind: "task" }])).rejects.toThrow();
  expect(await readFile(join(root, "undo", "journal.json"), "utf8")).toBe(journal);
});

it("逆写中途失败停在中间态，不自动回滚", async () => {
  const root = await seed();
  const before = await snapshot(root);
  await commitWrite(root, "delete_project", ["p1"]);
  await mkdir(join(root, "projects", "p1.json"), { recursive: true });
  await expect(undo(root)).rejects.toThrow();
  expect(await readdir(join(root, "items"))).toContain("i1.json");
  await rm(join(root, "projects", "p1.json"), { recursive: true, force: true });
  await undo(root);
  expect(await snapshot(root)).toEqual(before);
});
