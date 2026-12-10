import type { EventRecord } from "./events";

export type GoalPhase = "active" | "paused" | "blocked" | "complete";

export interface BlockedReason {
  code: string;
  message: string;
}

export interface GoalSnapshot {
  id: string;
  revision: number;
  objective: string;
  phase: GoalPhase;
  maxRounds: number;
  roundsStarted: number;
  blockedReason: BlockedReason | null;
}

function asString(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function parsePhase(value: unknown): GoalPhase {
  if (value === "paused" || value === "blocked" || value === "complete") return value;
  return "active";
}

function parseBlockedReason(value: unknown): BlockedReason | null {
  if (typeof value !== "object" || value === null) return null;
  const record = value as Record<string, unknown>;
  const code = asString(record.code);
  if (code === null) return null;
  return { code, message: asString(record.message) ?? "" };
}

function parseGoal(value: unknown): GoalSnapshot | null {
  if (typeof value !== "object" || value === null) return null;
  const record = value as Record<string, unknown>;
  const id = asString(record.id);
  if (id === null) return null;
  return {
    id,
    revision: typeof record.revision === "number" ? record.revision : 0,
    objective: asString(record.objective) ?? "",
    phase: parsePhase(record.phase),
    maxRounds: typeof record.max_rounds === "number" ? record.max_rounds : 0,
    roundsStarted: typeof record.rounds_started === "number" ? record.rounds_started : 0,
    blockedReason: parseBlockedReason(record.blocked_reason),
  };
}

/**
 * 当前目标：最后一条 `goal/updated` 的快照；缺 `goal` 键或显式 `null` 都表示没有目标。
 */
export function deriveGoal(records: readonly EventRecord[]): GoalSnapshot | null {
  let goal: GoalSnapshot | null = null;
  for (const record of records) {
    if (record.type !== "goal/updated") continue;
    goal = parseGoal(record.payload.goal);
  }
  return goal;
}

export interface GoalRound {
  seq: number;
  round: number;
  cap: number | null;
  objective: string | null;
}

interface RoundSource {
  kind?: unknown;
  round?: unknown;
  revision?: unknown;
}

/**
 * 目标轮次分隔线：`user/message.source.kind == "goal"` 的 `round`，`cap` 按 `revision`
 * 匹配当期快照的 `max_rounds`（找不到回落该轮之前最近一次快照）。`revision` 本身不是轮次。
 */
export function goalRounds(records: readonly EventRecord[]): GoalRound[] {
  const caps = new Map<number, number>();
  let latestCap: number | null = null;
  const rounds: GoalRound[] = [];
  for (const record of records) {
    if (record.type === "goal/updated") {
      const goal = parseGoal(record.payload.goal);
      if (goal !== null) {
        caps.set(goal.revision, goal.maxRounds);
        latestCap = goal.maxRounds;
      }
      continue;
    }
    if (record.type !== "user/message") continue;
    const source = record.payload.source;
    if (typeof source !== "object" || source === null) continue;
    const typed = source as RoundSource;
    if (typed.kind !== "goal" || typeof typed.round !== "number") continue;
    const revision = typeof typed.revision === "number" ? typed.revision : null;
    const cap = revision === null ? latestCap : (caps.get(revision) ?? latestCap);
    rounds.push({ seq: record.seq, round: typed.round, cap, objective: null });
  }
  return rounds;
}

export interface GoalBannerView {
  text: string;
  detail: string | null;
}

/** 只从 durable 相位派生轮末横幅；`stalled` 不落日志，因此不在这里。 */
export function goalBanner(goal: GoalSnapshot | null): GoalBannerView | null {
  if (goal === null) return null;
  if (goal.phase === "paused") return { text: "目标已暂停", detail: null };
  if (goal.phase === "complete") return { text: "目标已完成", detail: null };
  if (goal.phase !== "blocked") return null;
  const code = goal.blockedReason?.code ?? "";
  if (code === "round-limit") {
    return { text: "已用尽", detail: goal.blockedReason?.message ?? null };
  }
  return { text: "目标已阻塞", detail: goal.blockedReason?.message ?? null };
}

export function goalPhaseLabel(phase: GoalPhase): string {
  switch (phase) {
    case "paused":
      return "已暂停";
    case "blocked":
      return "已阻塞";
    case "complete":
      return "已完成";
    default:
      return "进行中";
  }
}
