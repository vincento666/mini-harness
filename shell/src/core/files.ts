import type { EventRecord } from "./events";

export type LineDiffType = "context" | "add" | "del";

export interface LineDiff {
  type: LineDiffType;
  text: string;
  oldLine: number | null;
  newLine: number | null;
}

export interface FileDiff {
  path: string;
  /** 完整读取的 before；没有基线时为 null。 */
  before: string | null;
  after: string;
  rows: LineDiff[];
  added: number;
  removed: number;
  truncated: boolean;
}

export interface DerivedChanges {
  order: string[];
  byPath: Map<string, FileDiff>;
  /** 单次 write/edit 调用对应的 diff，供工具行内联展示。 */
  byCall: Map<string, FileDiff>;
}

/** 一次交互（回合）内改过的文件：文件汇总卡片一行。 */
export interface FileChangeSummary {
  path: string;
  added: number;
  removed: number;
}

const CAPPED_MARK = "(Output capped.";
const LINE_TRUNCATED_MARK = "(line truncated to ";
const MAX_DIFF_LINES = 2000;

/** 词法归一：去开头 `./`、折叠重复 `/`；不复制宿主的 realpath/casefold。 */
export function normalizePath(path: string): string {
  let normalized = path.replace(/\\/g, "/");
  normalized = normalized.replace(/\/{2,}/g, "/");
  while (normalized.startsWith("./")) normalized = normalized.slice(2);
  if (normalized.length > 1 && normalized.endsWith("/")) {
    normalized = normalized.slice(0, -1);
  }
  return normalized;
}

function argPath(args: Record<string, unknown>): string | null {
  const value = args.file_path ?? args.path;
  return typeof value === "string" && value !== "" ? normalizePath(value) : null;
}

function argsOf(record: EventRecord): Record<string, unknown> {
  const value = record.payload.arguments;
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
}

/** 完整读取：offset 缺省或 1，且结果没有 capped / 单行截断尾注。 */
export function isFullRead(args: Record<string, unknown>, content: string): boolean {
  const offset = args.offset;
  if (offset !== undefined && offset !== null && offset !== 1) return false;
  if (content.includes(CAPPED_MARK)) return false;
  if (content.includes(LINE_TRUNCATED_MARK)) return false;
  return true;
}

/** 去掉宿主 read 的 `N: ` 行号前缀，得到可用于 diff 的原文。 */
export function stripNumbering(content: string): string {
  if (content === "") return "";
  return content
    .split("\n")
    .map((line) => line.replace(/^\d+: ?/, ""))
    .join("\n");
}

function splitLines(text: string): string[] {
  if (text === "") return [];
  return text.split("\n");
}

/** 行级 LCS diff；任一侧超过上限时截断并标记。 */
export function diffLines(
  before: string | null,
  after: string,
  limit = MAX_DIFF_LINES,
): { rows: LineDiff[]; added: number; removed: number; truncated: boolean } {
  const afterAll = splitLines(after);
  const beforeAll = before === null ? [] : splitLines(before);
  const truncated = beforeAll.length > limit || afterAll.length > limit;
  const left = beforeAll.slice(0, limit);
  const right = afterAll.slice(0, limit);

  if (before === null) {
    const rows: LineDiff[] = right.map((text, index) => ({
      type: "add",
      text,
      oldLine: null,
      newLine: index + 1,
    }));
    return { rows, added: right.length, removed: 0, truncated };
  }

  const n = left.length;
  const m = right.length;
  // dp[i][j] = left[i..] 与 right[j..] 的 LCS 长度。
  const width = m + 1;
  const dp = new Uint32Array((n + 1) * width);
  for (let i = n - 1; i >= 0; i -= 1) {
    for (let j = m - 1; j >= 0; j -= 1) {
      dp[i * width + j] =
        left[i] === right[j]
          ? dp[(i + 1) * width + j + 1] + 1
          : Math.max(dp[(i + 1) * width + j], dp[i * width + j + 1]);
    }
  }

  const rows: LineDiff[] = [];
  let added = 0;
  let removed = 0;
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (left[i] === right[j]) {
      rows.push({ type: "context", text: left[i], oldLine: i + 1, newLine: j + 1 });
      i += 1;
      j += 1;
    } else if (dp[(i + 1) * width + j] >= dp[i * width + j + 1]) {
      rows.push({ type: "del", text: left[i], oldLine: i + 1, newLine: null });
      removed += 1;
      i += 1;
    } else {
      rows.push({ type: "add", text: right[j], oldLine: null, newLine: j + 1 });
      added += 1;
      j += 1;
    }
  }
  while (i < n) {
    rows.push({ type: "del", text: left[i], oldLine: i + 1, newLine: null });
    removed += 1;
    i += 1;
  }
  while (j < m) {
    rows.push({ type: "add", text: right[j], oldLine: null, newLine: j + 1 });
    added += 1;
    j += 1;
  }
  return { rows, added, removed, truncated };
}

function buildFileDiff(path: string, before: string | null, after: string): FileDiff {
  const result = diffLines(before, after);
  return { path, before, after, ...result };
}

function applyEdit(
  content: string,
  oldString: string,
  newString: string,
  replaceAll: boolean,
): string | null {
  if (oldString === "") return null;
  const matches = content.split(oldString).length - 1;
  if (matches === 0) return null;
  if (matches > 1 && !replaceAll) return null;
  if (!replaceAll) {
    const index = content.indexOf(oldString);
    return content.slice(0, index) + newString + content.slice(index + oldString.length);
  }
  return content.split(oldString).join(newString);
}

/**
 * 从 durable 事件聚合变更：`read` 只做基线，`write`/`edit` 产出单次与聚合 diff；
 * `bash` 不计入。同一路径多次编辑以最初 before 与最后 after 比较。
 */
export function deriveFileChanges(records: readonly EventRecord[]): DerivedChanges {
  const calls = new Map<string, { name: string; args: Record<string, unknown> }>();
  const baselines = new Map<string, string>();
  const current = new Map<string, string>();
  const firstBefore = new Map<string, string | null>();
  const order: string[] = [];
  const byCall = new Map<string, FileDiff>();

  for (const record of records) {
    if (record.type === "tool/call") {
      const callId = record.payload.tool_call_id;
      const name = record.payload.name;
      if (typeof callId === "string" && typeof name === "string") {
        calls.set(callId, { name, args: argsOf(record) });
      }
      continue;
    }
    if (record.type !== "tool/result") continue;
    const callId = record.payload.tool_call_id;
    if (typeof callId !== "string") continue;
    const call = calls.get(callId);
    if (call === undefined) continue;
    if (record.payload.outcome !== "OK") continue;
    const path = argPath(call.args);
    if (path === null) continue;

    if (call.name === "read") {
      const content = typeof record.payload.content === "string" ? record.payload.content : "";
      if (!isFullRead(call.args, content)) continue;
      const text = stripNumbering(content);
      baselines.set(path, text);
      current.set(path, text);
      continue;
    }

    if (call.name === "write") {
      const after = typeof call.args.content === "string" ? call.args.content : "";
      const before = baselines.get(path) ?? null;
      if (!firstBefore.has(path)) firstBefore.set(path, before);
      current.set(path, after);
      byCall.set(callId, buildFileDiff(path, before, after));
      if (!order.includes(path)) order.push(path);
      continue;
    }

    if (call.name === "edit") {
      const oldString = typeof call.args.old_string === "string" ? call.args.old_string : "";
      const newString = typeof call.args.new_string === "string" ? call.args.new_string : "";
      const replaceAll = call.args.replace_all === true;
      const before = current.get(path) ?? baselines.get(path) ?? null;
      const applied = before === null ? null : applyEdit(before, oldString, newString, replaceAll);
      if (applied === null) continue;
      if (!firstBefore.has(path)) firstBefore.set(path, before);
      current.set(path, applied);
      byCall.set(callId, buildFileDiff(path, before, applied));
      if (!order.includes(path)) order.push(path);
    }
  }

  const byPath = new Map<string, FileDiff>();
  for (const path of order) {
    byPath.set(path, buildFileDiff(path, firstBefore.get(path) ?? null, current.get(path) ?? ""));
  }
  return { order, byPath, byCall };
}

/**
 * 某段 seq 区间（一次交互）内被 write/edit 改过的文件。
 * 增删行数取聚合 diff（与右栏「代码变更」同口径），顺序取文件首次变更的先后。
 */
export function fileChangesInRange(
  records: readonly EventRecord[],
  start: number,
  end: number,
  changes: DerivedChanges = deriveFileChanges(records),
): FileChangeSummary[] {
  const calls = new Map<string, { name: string; args: Record<string, unknown> }>();
  const touched = new Set<string>();
  for (const record of records) {
    if (record.type === "tool/call") {
      const callId = record.payload.tool_call_id;
      const name = record.payload.name;
      if (typeof callId === "string" && typeof name === "string") {
        calls.set(callId, { name, args: argsOf(record) });
      }
      continue;
    }
    if (record.type !== "tool/result") continue;
    if (record.seq < start || record.seq > end) continue;
    if (record.payload.outcome !== "OK") continue;
    const callId = record.payload.tool_call_id;
    if (typeof callId !== "string") continue;
    const call = calls.get(callId);
    if (call === undefined || (call.name !== "write" && call.name !== "edit")) continue;
    const path = argPath(call.args);
    if (path !== null) touched.add(path);
  }
  const summaries: FileChangeSummary[] = [];
  for (const path of changes.order) {
    if (!touched.has(path)) continue;
    const diff = changes.byPath.get(path);
    if (diff === undefined) continue;
    summaries.push({ path, added: diff.added, removed: diff.removed });
  }
  return summaries;
}
