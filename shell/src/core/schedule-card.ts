/**
 * 日程写入计划确认卡的纯数据层（`kind:'schedule'` 这一种卡片类型；`mode:'plan'` 是批量模式，
 * `mode:'created' | 'resched'` 是单行结果态）。纯 TS，无 DOM、无副作用。
 *
 * 约束（ADR-0083 §7 / 2026-12-31 裁决）：
 * - 采纳（勾选）默认开、落 inbox（开关）默认关；`delete` 行只有一个控件；
 * - 卡片不展示 A-7 四类信息、批次摘要、`plan_id` 与计划级改动理由；
 * - 计划态不显示「已排期／已改期」；撤销只做单行（没有整批撤销）。
 */

export type ScheduleCardMode = "plan" | "created" | "resched";
export type SchedulePlanStatus =
  | "plan"
  | "answered"
  | "expired"
  | "rejected"
  | "replaced"
  | "executed";
export type SchedulePlanOp = "create" | "update" | "delete";

export interface SchedulePlanTime {
  plainDate?: string | null;
  endsDate?: string | null;
  startsAt?: string | null;
  endsAt?: string | null;
  /** 仅 `display.before` 带：目标条目的 kind（删除行撤销时重建要用）。 */
  kind?: string;
}

export interface SchedulePlanDisplay {
  title: string;
  projectId: string;
  op: SchedulePlanOp;
  before: SchedulePlanTime | null;
  after: SchedulePlanTime | null;
}

export interface SchedulePlanRowResult {
  attempts: number;
  succeeded: boolean;
  /** 实际写入参数（冲突调整重试后会与计划行不同 → 结果回卡可见）。 */
  actual?: Record<string, unknown>;
  /** 写前完整前像（只读快照）：单行撤销按它还原；缺失时拒绝撤销。 */
  before?: Record<string, unknown>;
  /** 已单行撤销：按钮禁用、不可重复补偿。 */
  undone?: boolean;
}

export interface SchedulePlanRowView {
  row_id: string;
  op: SchedulePlanOp;
  target_id: string | null;
  display: SchedulePlanDisplay;
  write?: Record<string, unknown>;
  result?: SchedulePlanRowResult | null;
}

export interface SchedulePlanView {
  plan_id: string;
  status: SchedulePlanStatus;
  round: number;
  expires_at: string;
  rows: SchedulePlanRowView[];
}

/** 行内两个独立控件：采纳（勾选）+ 落 inbox（开关）。默认：采纳开、落 inbox 关。 */
export interface PlanRowState {
  adopt: boolean;
  inbox: boolean;
}

export type InboxTriState = "off" | "mixed" | "on";

export function defaultRowStates(rows: readonly SchedulePlanRowView[]): Record<string, PlanRowState> {
  const states: Record<string, PlanRowState> = {};
  for (const row of rows) states[row.row_id] = { adopt: true, inbox: false };
  return states;
}

/** 落 inbox 只作用于已采纳且非 delete 的行（删除没有 inbox 落点）。 */
export function inboxTargets(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
): SchedulePlanRowView[] {
  return rows.filter((row) => row.op !== "delete" && states[row.row_id]?.adopt === true);
}

export function triStateInbox(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
): InboxTriState {
  const targets = inboxTargets(rows, states);
  if (targets.length === 0) return "off";
  const on = targets.filter((row) => states[row.row_id]?.inbox === true).length;
  if (on === 0) return "off";
  return on === targets.length ? "on" : "mixed";
}

export function setAllInbox(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
  value: boolean,
): Record<string, PlanRowState> {
  const next: Record<string, PlanRowState> = { ...states };
  for (const row of rows) {
    const state = next[row.row_id];
    if (state === undefined) continue;
    next[row.row_id] = { adopt: state.adopt, inbox: row.op === "delete" ? false : value };
  }
  return next;
}

export function toggleAllInbox(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
): Record<string, PlanRowState> {
  return setAllInbox(rows, states, triStateInbox(rows, states) !== "on");
}

export function setAllAdopt(states: Record<string, PlanRowState>, value: boolean): Record<string, PlanRowState> {
  const next: Record<string, PlanRowState> = {};
  for (const [rowId, state] of Object.entries(states)) {
    next[rowId] = { adopt: value, inbox: value ? state.inbox : false };
  }
  return next;
}

export function inboxCount(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
): number {
  return inboxTargets(rows, states).filter((row) => states[row.row_id]?.inbox === true).length;
}

/** 计划态「调整时间」：改写计划行的写入时间；该行凭证作废（重新勾选，变成未采纳）。 */
export function editPlanRowTime(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
  rowId: string,
  after: SchedulePlanTime,
): { rows: SchedulePlanRowView[]; states: Record<string, PlanRowState> } {
  const nextRows = rows.map((row) =>
    row.row_id === rowId
      ? { ...row, display: { ...row.display, after: { ...(row.display.after ?? {}), ...after } } }
      : row,
  );
  const nextStates: Record<string, PlanRowState> = { ...states, [rowId]: { adopt: false, inbox: false } };
  return { rows: nextRows, states: nextStates };
}

/** 提交体：`{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`。 */
export function decisionBody(
  rows: readonly SchedulePlanRowView[],
  states: Record<string, PlanRowState>,
  rejectAll: boolean,
  opinion = "",
): { rows: { row_id: string; adopt: boolean; to_inbox: boolean }[]; reject_all: boolean; opinion: string } {
  return {
    rows: rejectAll
      ? []
      : rows.map((row) => ({
          row_id: row.row_id,
          adopt: states[row.row_id]?.adopt === true,
          to_inbox: row.op !== "delete" && states[row.row_id]?.inbox === true,
        })),
    reject_all: rejectAll,
    opinion: opinion,
  };
}

/** 倒计时：按服务端 `expires_at`（绝对 deadline）算剩余毫秒；只用于显示，不用于判定过期。 */
export function remainingMs(expiresAt: string | null, nowMs: number): number | null {
  if (expiresAt === null) return null;
  const deadline = Date.parse(expiresAt);
  if (Number.isNaN(deadline)) return null;
  return Math.max(0, deadline - nowMs);
}

export function formatCountdown(ms: number | null): string {
  if (ms === null) return "";
  const total = Math.ceil(ms / 1000);
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export function timeLabel(time: SchedulePlanTime | null): string {
  if (time === null) return "—";
  const date = time.plainDate ?? "待定";
  const start = time.startsAt ?? "";
  const end = time.endsAt ?? "";
  if (start === "" && end === "") return date;
  return `${date} ${start}${end === "" ? "" : `–${end}`}`;
}

/** 行时间显示：内核给 delete 行 `after:{}`、只改时段的 update 行 `after` 缺 `plainDate`，
 *  直接取 `after` 会显示「待定」。按 before+after 合并出可读时间：`after` 里显式给的字段
 *  （含显式 `null` = 清空）覆盖 `before`，没给的沿用 `before`。 */
export function mergedTime(display: SchedulePlanDisplay): SchedulePlanTime | null {
  const before = display.before ?? null;
  const after = display.after ?? null;
  if (before === null && after === null) return null;
  const base = before ?? {};
  const overlay = after ?? {};
  const merged: SchedulePlanTime = {};
  for (const key of ["plainDate", "endsDate", "startsAt", "endsAt"] as const) {
    const given = Object.prototype.hasOwnProperty.call(overlay, key) && overlay[key] !== undefined && overlay[key] !== "";
    const picked = given ? overlay[key] : base[key];
    if (typeof picked === "string" && picked !== "") merged[key] = picked;
  }
  return merged;
}


/** 冲突调整可动的时间／时长字段（与内核同一口径）。 */
export const PLAN_TIME_FIELDS = ["plainDate", "endsDate", "startsAt", "endsAt", "estimatedMinutes"] as const;

/** 结果回卡可见：实际写入参数与计划行不同 → 「已按冲突调整」（按值比较，不看字段是否存在）。 */
export function planRowChanged(row: SchedulePlanRowView): boolean {
  const actual = row.result?.actual;
  if (actual === undefined || actual === null) return false;
  const plan = row.write ?? {};
  return PLAN_TIME_FIELDS.some((key) => (plan[key] ?? null) !== (actual[key] ?? null));
}

/** 实际写入的时间标签（结果态显示）：以 `result.actual` 为准，没有时退回计划值。 */
export function actualTimeLabel(row: SchedulePlanRowView): string {
  const actual = row.result?.actual;
  if (actual === undefined || actual === null) {
    return timeLabel(mergedTime(row.display));
  }
  return timeLabel({
    plainDate: typeof actual.plainDate === "string" ? actual.plainDate : null,
    startsAt: typeof actual.startsAt === "string" ? actual.startsAt : null,
    endsAt: typeof actual.endsAt === "string" ? actual.endsAt : null,
  });
}

/** workbench PUT 端点认得的可写字段（白名单；id / version / schemaVersion 等元字段不进 body）。 */
export const UPDATE_BODY_FIELDS = [
  "title",
  "kind",
  "projectId",
  "status",
  "stageId",
  "plainDate",
  "endsDate",
  "startsAt",
  "endsAt",
  "estimatedMinutes",
  "assigneeId",
  "timelineRank",
] as const;

/**
 * 改动行单行撤销：写回前校验写前完整前像是否齐备。
 * 必须有的：`kind` / `title` / `projectId` / `status`（非空字符串）；时间对 `startsAt`/`endsAt`
 * 成对出现（只给一个 → 不齐）。不齐备就拒绝撤销并明确提示——不得「撤销成功但没还原」。
 * 返回缺失的字段名列表（空 = 齐备）。
 */
export function updateBeforeMissing(before: Record<string, unknown>): string[] {
  const missing: string[] = [];
  for (const key of ["kind", "title", "projectId", "status"] as const) {
    const value = before[key];
    if (typeof value !== "string" || value === "") missing.push(key);
  }
  const hasStart = typeof before.startsAt === "string" && before.startsAt !== "";
  const hasEnd = typeof before.endsAt === "string" && before.endsAt !== "";
  if (hasStart !== hasEnd) missing.push("startsAt/endsAt");
  return missing;
}

/** 改动行写过哪些可写字段（计划的 `write` ∪ 实际写入的 `actual`，只看白名单字段）。 */
export function updateTouchedFields(row: SchedulePlanRowView): string[] {
  const keys = new Set<string>();
  for (const src of [row.write ?? {}, row.result?.actual ?? {}]) {
    for (const key of Object.keys(src)) keys.add(key);
  }
  return UPDATE_BODY_FIELDS.filter((key) => keys.has(key));
}

/**
 * 改动行单行撤销的写回体：
 * - 前像有值的字段按前像原值写回；
 * - 前像里**没值**、但这次写动过的字段 → 显式 `null` 清空（workbench PUT 的显式 null = 清除；
 *   不带会被端点视作「保持现值」→ 撤销后仍是写入值 = 静默没还原）。
 * 只写白名单字段，不带 id / version / schemaVersion 等元字段；绝不把没写过的字段写成 null。
 */
export function updateUndoPatch(
  before: Record<string, unknown>,
  touched: readonly string[],
): Record<string, unknown> {
  const patch: Record<string, unknown> = {};
  const absent = (key: string): boolean => {
    const value = before[key];
    return !(typeof value === "string" && value !== "");
  };
  for (const key of UPDATE_BODY_FIELDS) {
    if (key === "estimatedMinutes") continue;
    const value = before[key];
    if (typeof value === "string" && value !== "") patch[key] = value;
  }
  const estimated = before.estimatedMinutes;
  if (typeof estimated === "number" && Number.isInteger(estimated) && estimated >= 0) {
    patch.estimatedMinutes = estimated;
  }
  const touchedSet = new Set(touched);
  if ((touchedSet.has("startsAt") || touchedSet.has("endsAt")) && absent("startsAt") && absent("endsAt")) {
    patch.startsAt = null;
    patch.endsAt = null;
  }
  for (const key of ["plainDate", "endsDate", "stageId", "assigneeId", "timelineRank"]) {
    if (touchedSet.has(key) && absent(key)) patch[key] = null;
  }
  if (touchedSet.has("estimatedMinutes") && typeof before.estimatedMinutes !== "number") {
    patch.estimatedMinutes = null;
  }
  return patch;
}
