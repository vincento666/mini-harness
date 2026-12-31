import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "vitest";
import {
  ensureWorkspaceDirectories,
  listProjects,
  putProject,
} from "@schedule-workbench/core";

test("putProject assigns a valid unique id for non-Latin titles", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-projects-"));
  await ensureWorkspaceDirectories(root);

  const first = await putProject(root, { title: "内容生产" });
  expect(first.id).toMatch(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);
  expect(first.title).toBe("内容生产");

  const second = await putProject(root, { title: "视频排期" });
  expect(second.id).toMatch(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);
  expect(second.id).not.toBe(first.id);

  expect(await listProjects(root)).toHaveLength(2);
});

test("putProject does not overwrite a different-titled project with the same slug", async () => {
  const root = await mkdtemp(join(tmpdir(), "sw-core-projects-"));
  await ensureWorkspaceDirectories(root);

  const first = await putProject(root, { title: "Alpha One" });
  expect(first.id).toBe("alpha-one");

  // Same slug ("alpha-one"), different title: must not overwrite the first project.
  const second = await putProject(root, { title: "alpha-one" });
  expect(second.id).not.toBe(first.id);
  const projects = await listProjects(root);
  expect(projects).toHaveLength(2);
  expect(projects.find((p) => p.id === first.id)?.title).toBe("Alpha One");
});
