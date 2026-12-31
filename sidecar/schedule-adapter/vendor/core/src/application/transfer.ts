import { cp, mkdir, readdir, rm } from "node:fs/promises";
import { join } from "node:path";
import { z } from "zod";

import { itemSchema, type ScheduleItem } from "../domain/item.js";
import { projectSchema, type Project } from "../domain/project.js";
import { workspaceSchema, type Workspace } from "../domain/workspace.js";
import { listItems, listProjects } from "./schedule-service.js";
import { readJson, writeJsonAtomic } from "../storage/json-files.js";

export interface WorkspaceExport {
  workspace: Workspace;
  projects: Project[];
  items: ScheduleItem[];
}

const exportSchema = z.object({
  workspace: workspaceSchema,
  projects: z.array(projectSchema),
  items: z.array(itemSchema),
});

export async function exportWorkspace(root: string): Promise<WorkspaceExport> {
  const workspace = workspaceSchema.parse(await readJson(join(root, "workspace.json")));
  const projects = await listProjects(root);
  const { canonical: items } = await listItems(root, false);
  return { workspace, projects, items };
}

/**
 * Validate the payload, back up the current workspace to
 * `backupsRoot/<iso-timestamp>/`, then replace workspace.json + projects + items.
 * Throws (ZodError) before any write when the payload is invalid.
 */
export async function importWorkspace(
  root: string,
  data: unknown,
  backupsRoot: string,
): Promise<{ backupDir: string }> {
  const parsed = exportSchema.parse(data);

  // Guard against importing duplicate project/item ids silently.
  const projectIds = new Set(parsed.projects.map((p) => p.id));
  const itemIds = new Set(parsed.items.map((i) => i.id));
  if (projectIds.size !== parsed.projects.length || itemIds.size !== parsed.items.length) {
    throw new Error("duplicate ids in import payload");
  }

  const backupDir = join(backupsRoot, new Date().toISOString().replace(/[:.]/g, "-"));
  await mkdir(backupDir, { recursive: true });
  await cp(root, backupDir, { recursive: true });

  await writeJsonAtomic(join(root, "workspace.json"), parsed.workspace);

  for (const directory of ["projects", "items"]) {
    const dir = join(root, directory);
    await rm(dir, { recursive: true, force: true });
    await mkdir(dir, { recursive: true });
  }
  for (const project of parsed.projects) {
    await writeJsonAtomic(join(root, "projects", `${project.id}.json`), project);
  }
  for (const item of parsed.items) {
    await writeJsonAtomic(join(root, "items", `${item.id}.json`), item);
  }

  return { backupDir };
}

export async function listBackupDirs(backupsRoot: string): Promise<string[]> {
  try {
    return await readdir(backupsRoot);
  } catch {
    return [];
  }
}
