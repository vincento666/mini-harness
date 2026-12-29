import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

/** 固定「今天」：2026-12-25（周五），矩阵窗口从周一 2026-12-21 起 28 天。 */
export const SCHEDULE_TODAY = "2026-12-25";
/** 隔离 workbench 根：shell/.e2e-schedule/workbench-root（不碰开发环境的 3210 root）。 */
export const WORKBENCH_ROOT = fileURLToPath(
  new URL("../../.e2e-schedule/workbench-root", import.meta.url),
);
const STAMP = "2026-12-01T00:00:00.000Z";
const base = { schemaVersion: 1, version: 1, createdAt: STAMP, updatedAt: STAMP };
const stages = [
  ["todo", "待办", "blue"],
  ["doing", "进行中", "green"],
  ["review", "待评审", "purple"],
  ["done", "完成", "teal"],
].map(([id, title, colorToken]) => ({ id, title, colorToken }));
const workspace = {
  schemaVersion: 1,
  id: "default",
  name: "Schedule Fusion Verification",
  defaultTimeZone: "UTC",
  weekStart: "monday",
  aiWritePolicy: "manual_each",
  stages,
  dailyCapacityMinutes: 480,
  version: 1,
  createdAt: STAMP,
  updatedAt: STAMP,
};
const projects = [
  ["personal", "个人", "purple"],
  ["alpha", "团队项目", "blue"],
].map(([id, title, colorToken]) => ({ ...base, id, title, colorToken }));
const item = (overrides: Record<string, unknown>): Record<string, unknown> => ({
  ...base,
  status: "planned",
  ...overrides,
});
const items = [
  item({ id: "P1", projectId: "personal", title: "撰写周报", kind: "task", plainDate: "2026-12-25", estimatedMinutes: 60, stageId: "todo" }),
  item({ id: "P2", projectId: "personal", title: "深度工作", kind: "time_block", plainDate: "2026-12-25", startsAt: "09:00", endsAt: "10:30", status: "in_progress", estimatedMinutes: 90, actualMinutes: 15, stageId: "doing" }),
  item({ id: "R1", projectId: "personal", title: "周报验收", kind: "time_block", plainDate: "2026-12-26", startsAt: "14:00", endsAt: "14:30", estimatedMinutes: 30, refTaskId: "P1" }),
  item({ id: "U1", projectId: "personal", title: "整理收件箱", kind: "task", estimatedMinutes: 20, stageId: "todo" }),
  item({ id: "A1", projectId: "alpha", title: "团队评审", kind: "task", plainDate: "2026-12-24", status: "in_progress", estimatedMinutes: 45, stageId: "review" }),
  item({ id: "A2", projectId: "alpha", title: "阶段里程碑", kind: "milestone", plainDate: "2026-12-28", stageId: "done" }),
  item({ id: "A3", projectId: "alpha", title: "联调会议", kind: "time_block", plainDate: "2026-12-25", startsAt: "15:00", endsAt: "16:00", estimatedMinutes: 60, stageId: "doing" }),
];

/** 每个用例前把隔离 workbench root 重置为固定夹具。 */
export function resetWorkbenchFixture(root: string = WORKBENCH_ROOT): void {
  rmSync(root, { recursive: true, force: true });
  for (const dir of ["items", "projects", "proposals", "audit"]) {
    mkdirSync(join(root, dir), { recursive: true });
  }
  const put = (rel: string, value: unknown): void => {
    writeFileSync(join(root, rel), `${JSON.stringify(value, null, 2)}\n`);
  };
  put("workspace.json", workspace);
  for (const project of projects) put(`projects/${String(project.id)}.json`, project);
  for (const entry of items) put(`items/${String(entry.id)}.json`, entry);
}

/** 模拟 CLI / 进程外直接改文件（不触发 SSE），用于制造真实 409 过期版本。 */
export function bumpItemOnDisk(root: string, id: string, patch: Record<string, unknown>): void {
  const path = join(root, "items", `${id}.json`);
  const current = JSON.parse(readFileSync(path, "utf8")) as Record<string, unknown>;
  const next = { ...current, ...patch, version: Number(current.version) + 1, updatedAt: new Date().toISOString() };
  writeFileSync(path, `${JSON.stringify(next, null, 2)}\n`);
}
