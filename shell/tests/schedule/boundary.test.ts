import { readdirSync, readFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { expect, test } from "vitest";

const ROOT = resolve(process.cwd(), "src/schedule");
const SRC = resolve(process.cwd(), "src");

function walk(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(p));
    else if (entry.name.endsWith(".ts")) out.push(p);
  }
  return out;
}

test("schedule 模块不越过边界：不 import 会话内核、app store、Node 内置、mini_harness", () => {
  const files = walk(ROOT);
  expect(files.length).toBeGreaterThan(0);
  const bad: string[] = [];
  for (const file of files) {
    const src = readFileSync(file, "utf8");
    for (const m of src.matchAll(/(?:from\s+|import\s*\(\s*)["']([^"']+)["']/g)) {
      const spec = m[1];
      if (spec.startsWith("node:") || spec.startsWith("@schedule-workbench"))
        bad.push(`${file} -> ${spec}`);
      if (spec.startsWith(".")) {
        const target = relative(SRC, resolve(dirname(file), spec));
        if (
          target === "core" ||
          target.startsWith("core/") ||
          target === "stores/app" ||
          target.startsWith("stores/app.")
        )
          bad.push(`${file} -> ${spec}`);
      }
      if (spec.includes("mini_harness")) bad.push(`${file} -> ${spec}`);
    }
  }
  expect(bad).toEqual([]);
});
