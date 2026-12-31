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
