import type { EventRecord } from "./events";

/** 与内核 `metering.usage_from_payload` 同口径的四桶。 */
export interface Usage {
  input_uncached: number;
  cache_read: number;
  cache_write: number;
  output: number;
}

export interface StepUsage {
  step_id: string;
  usage: Usage;
  reasoning: number;
}

export interface UsageReport {
  steps: StepUsage[];
  total: Usage;
  reasoning: number;
  hasUsage: boolean;
}

export type OccupancyLevel = "normal" | "amber" | "red";

export interface WindowOccupancy {
  used: number;
  limit: number;
  reserve: number;
  ratio: number;
  reserveRatio: number;
  level: OccupancyLevel;
}

export interface StepSpeed {
  /** 未定稿或没有可计算的时长时为 null。 */
  tokensPerSecond: number | null;
  running: boolean;
}

const ZERO: Usage = { input_uncached: 0, cache_read: 0, cache_write: 0, output: 0 };

function positiveInt(value: unknown): number {
  return typeof value === "number" && Number.isInteger(value) && value > 0 ? value : 0;
}

function intOrZero(value: unknown): number {
  return typeof value === "number" && Number.isInteger(value) ? Math.max(0, value) : 0;
}

function objectOf(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : null;
}

/**
 * 只看 `usage` 字段；没有就是 null，不按缺省值猜。
 * `input_tokens` 是整数时它已是未缓存部分（适配器口径），不再减缓存。
 */
export function usageFromResponse(payload: Record<string, unknown>): Usage | null {
  const raw = objectOf(payload.usage);
  if (raw === null) return null;
  const cached = positiveInt(raw.cache_read_tokens) || positiveInt(raw.prompt_cache_hit_tokens);
  const inputTokens = raw.input_tokens;
  const uncached = Number.isInteger(inputTokens)
    ? intOrZero(inputTokens)
    : Math.max(positiveInt(raw.prompt_tokens) - cached, 0);
  return {
    input_uncached: uncached,
    cache_read: cached,
    cache_write: positiveInt(raw.cache_write_tokens),
    output: positiveInt(raw.output_tokens) || positiveInt(raw.completion_tokens),
  };
}

function reasoningOf(payload: Record<string, unknown>): number {
  const raw = objectOf(payload.usage);
  if (raw === null) return 0;
  const details = objectOf(raw.completion_tokens_details);
  return positiveInt(raw.reasoning_tokens) || positiveInt(details?.reasoning_tokens);
}

function plus(left: Usage, right: Usage): Usage {
  return {
    input_uncached: left.input_uncached + right.input_uncached,
    cache_read: left.cache_read + right.cache_read,
    cache_write: left.cache_write + right.cache_write,
    output: left.output + right.output,
  };
}

/** 按 step 聚合：同一步后写替换前一条；总量是各步之和。compaction 响应同样计入。 */
export function collectUsage(records: readonly EventRecord[]): UsageReport {
  const order: string[] = [];
  const perStep = new Map<string, StepUsage>();
  for (const record of records) {
    if (record.type !== "model/response") continue;
    const stepId = record.payload.step_id;
    if (typeof stepId !== "string") continue;
    const usage = usageFromResponse(record.payload);
    if (usage === null) continue;
    if (!perStep.has(stepId)) order.push(stepId);
    perStep.set(stepId, { step_id: stepId, usage, reasoning: reasoningOf(record.payload) });
  }
  const steps = order.map((stepId) => perStep.get(stepId) as StepUsage);
  let total = ZERO;
  let reasoning = 0;
  for (const step of steps) {
    total = plus(total, step.usage);
    reasoning += step.reasoning;
  }
  return { steps, total, reasoning, hasUsage: steps.length > 0 };
}

function sumUsage(usage: Usage): number {
  return usage.input_uncached + usage.cache_read + usage.cache_write + usage.output;
}

function latestUsage(records: readonly EventRecord[]): Usage | null {
  let latest: Usage | null = null;
  for (const record of records) {
    if (record.type !== "model/response") continue;
    const usage = usageFromResponse(record.payload);
    if (usage !== null) latest = usage;
  }
  return latest;
}

/** 窗口占用：分母/保留线取 `session/start`，分子取最近一次带 usage 的响应四桶和。 */
export function windowOccupancy(records: readonly EventRecord[]): WindowOccupancy | null {
  const start = records.find((record) => record.type === "session/start");
  if (start === undefined) return null;
  const limit = start.payload.window;
  if (typeof limit !== "number" || !Number.isInteger(limit) || limit <= 0) return null;
  const usage = latestUsage(records);
  if (usage === null) return null;
  const reserve = intOrZero(start.payload.reserve);
  const used = sumUsage(usage);
  const ratio = Math.min(1, used / limit);
  return {
    used,
    limit,
    reserve,
    ratio,
    reserveRatio: Math.min(1, reserve / limit),
    level: ratio > 0.95 ? "red" : ratio > 0.8 ? "amber" : "normal",
  };
}

function tsOf(record: EventRecord): number {
  return Date.parse(record.ts);
}

interface StepBounds {
  requestTs: number | null;
  responseTs: number | null;
  firstChunkTs: number | null;
  lastChunkTs: number | null;
  output: number;
  finalized: boolean;
}

/** 每个非 compaction step 的末速率；流式中 running=true 且速率为 null。 */
export function stepSpeeds(records: readonly EventRecord[]): Map<string, StepSpeed> {
  const bounds = new Map<string, StepBounds>();
  const compactionSteps = new Set<string>();
  const ensure = (stepId: string): StepBounds => {
    let entry = bounds.get(stepId);
    if (entry === undefined) {
      entry = {
        requestTs: null,
        responseTs: null,
        firstChunkTs: null,
        lastChunkTs: null,
        output: 0,
        finalized: false,
      };
      bounds.set(stepId, entry);
    }
    return entry;
  };

  for (const record of records) {
    const stepId = record.payload.step_id;
    if (typeof stepId !== "string") continue;
    if (record.type === "model/request") {
      if (record.payload.purpose === "compaction") {
        compactionSteps.add(stepId);
        continue;
      }
      const entry = ensure(stepId);
      if (entry.requestTs === null) entry.requestTs = tsOf(record);
      continue;
    }
    if (record.type === "assistant/chunk") {
      if (compactionSteps.has(stepId)) continue;
      const entry = ensure(stepId);
      const ts = tsOf(record);
      if (!Number.isFinite(ts)) continue;
      if (entry.firstChunkTs === null) entry.firstChunkTs = ts;
      entry.lastChunkTs = ts;
      continue;
    }
    if (record.type === "model/response") {
      if (record.payload.purpose === "compaction" || compactionSteps.has(stepId)) {
        compactionSteps.add(stepId);
        continue;
      }
      const usage = usageFromResponse(record.payload);
      if (usage === null) continue;
      const entry = ensure(stepId);
      entry.responseTs = tsOf(record);
      entry.output = usage.output;
      entry.finalized = true;
    }
  }

  const speeds = new Map<string, StepSpeed>();
  for (const [stepId, entry] of bounds) {
    if (!entry.finalized) {
      speeds.set(stepId, { tokensPerSecond: null, running: true });
      continue;
    }
    const first =
      entry.firstChunkTs !== null && entry.lastChunkTs !== null
        ? entry.firstChunkTs
        : entry.requestTs;
    const last =
      entry.firstChunkTs !== null && entry.lastChunkTs !== null
        ? entry.lastChunkTs
        : entry.responseTs;
    const seconds = first === null || last === null ? 0 : (last - first) / 1000;
    const tokensPerSecond =
      entry.output > 0 && seconds > 0 ? Math.round(entry.output / seconds) : null;
    speeds.set(stepId, { tokensPerSecond, running: false });
  }
  return speeds;
}
