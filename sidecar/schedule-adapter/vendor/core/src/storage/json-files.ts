import { mkdir, readdir, readFile, rename, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { randomUUID } from "node:crypto";

export const workspaceDirectories = ["projects", "items", "proposals", "audit"] as const;

export async function ensureWorkspaceDirectories(root: string): Promise<void> {
  await mkdir(root, { recursive: true });
  await Promise.all(
    workspaceDirectories.map((directory) =>
      mkdir(join(root, directory), { recursive: true }),
    ),
  );
}

export async function writeJsonAtomic(
  path: string,
  value: unknown,
): Promise<void> {
  await mkdir(dirname(path), { recursive: true });
  const temporaryPath = `${path}.${randomUUID()}.tmp`;
  await writeFile(temporaryPath, `${JSON.stringify(value, null, 2)}\n`, "utf8");
  await rename(temporaryPath, path);
}

export async function readJson(path: string): Promise<unknown> {
  return JSON.parse(await readFile(path, "utf8"));
}

export async function readJsonIfExists(path: string): Promise<unknown | undefined> {
  try {
    return await readJson(path);
  } catch (error: unknown) {
    if (
      error instanceof Error &&
      "code" in error &&
      error.code === "ENOENT"
    ) {
      return undefined;
    }
    throw error;
  }
}

export async function readJsonDirectory(path: string): Promise<unknown[]> {
  const entries = await readdir(path, { withFileTypes: true });
  const files = entries
    .filter((entry) => entry.isFile() && entry.name.endsWith(".json"))
    .sort((left, right) => left.name.localeCompare(right.name));
  return Promise.all(files.map((entry) => readJson(join(path, entry.name))));
}
