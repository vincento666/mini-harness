import { mkdtemp, readdir, readFile } from "node:fs/promises";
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

export async function seed(): Promise<string> {
  const root = await mkdtemp(join(tmpdir(), "schedule-adapter-"));
  const timestamp = new Date().toISOString();
  await ensureWorkspaceDirectories(root);
  await writeJsonAtomic(join(root, "workspace.json"), {
    schemaVersion: 1,
    id: "default",
    name: "w",
    defaultTimeZone: "UTC",
    weekStart: "monday",
    aiWritePolicy: "manual_each",
    version: 1,
    createdAt: timestamp,
    updatedAt: timestamp,
  });
  await commitWrite(root, "put_project", [{ id: "p1", title: "P1" }]);
  await commitWrite(root, "put_item", [
    { id: "i1", projectId: "p1", title: "I1", kind: "task", plainDate: "2026-01-01" },
  ]);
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

export const cases: { op: string; args: unknown[] }[] = [
  { op: "put_item", args: [{ id: "i2", projectId: "p1", title: "I2", kind: "task", plainDate: "2026-01-02" }] },
  { op: "delete_item", args: ["i1"] },
  { op: "put_project", args: [{ id: "p2", title: "P2" }] },
  { op: "delete_project", args: ["p1"] },
];

for (const { op, args } of cases) {
  it(`${op}：写 → undo 复原 → redo 复现`, async () => {
    const root = await seed();
    const before = await snapshot(root);
    expect((await commitWrite(root, op, args)).committed).toBe(true);
    const after = await snapshot(root);
    expect(after).not.toEqual(before);
    await undo(root);
    expect(await snapshot(root)).toEqual(before);
    await redo(root);
    expect(await snapshot(root)).toEqual(after);
  });
}
