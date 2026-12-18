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

interface StepState {
  requestTs: number | null;
  responseTs: number | null;
  firstChunkTs: number | null;
  lastChunkTs: number | null;
  firstTextTs: number | null;
  lastTextTs: number | null;
  firstReasoningTs: number | null;
  lastReasoningTs: number | null;
  output: number;
  reasoning: number;
  finalized: boolean;
  lastSeq: number;
}

function stateOf(states: Map<string, StepState>, stepId: string): StepState {
  let entry = states.get(stepId);
  if (entry === undefined) {
    entry = {
      requestTs: null,
      responseTs: null,
      firstChunkTs: null,
      lastChunkTs: null,
      firstTextTs: null,
      lastTextTs: null,
      firstReasoningTs: null,
      lastReasoningTs: null,
      output: 0,
      reasoning: 0,
      finalized: false,
      lastSeq: -1,
    };
    states.set(stepId, entry);
  }
  return entry;
}

function touch(entry: StepState, record: EventRecord): void {
  entry.lastSeq = Math.max(entry.lastSeq, record.seq);
}

function isCompaction(record: EventRecord): boolean {
  return record.payload.purpose === "compaction";
}

function isDelta(record: EventRecord, type: string, text: unknown): boolean {
  return record.payload.type === type && typeof text === "string" && text !== "";
}

/**
 * 单次遍历收集每步的边界。压缩只跳过记录本身：内核里压缩请求/响应复用当前步的
 * `step_id`，按步排除会连带丢掉该步自己的 delta 与正式响应。
 */
function walkSteps(records: readonly EventRecord[]): Map<string, StepState> {
  const states = new Map<string, StepState>();
  for (const record of records) {
    const stepId = record.payload.step_id;
    if (typeof stepId !== "string") continue;
    if (record.type === "model/request") {
      if (isCompaction(record)) continue;
      const entry = stateOf(states, stepId);
      touch(entry, record);
      if (entry.requestTs === null) entry.requestTs = tsOf(record);
      continue;
    }
    if (record.type === "assistant/chunk") {
      const entry = stateOf(states, stepId);
      touch(entry, record);
      const ts = tsOf(record);
      if (!Number.isFinite(ts)) continue;
      if (entry.firstChunkTs === null) entry.firstChunkTs = ts;
      entry.lastChunkTs = ts;
      if (isDelta(record, "text-delta", record.payload.text)) {
        if (entry.firstTextTs === null) entry.firstTextTs = ts;
        entry.lastTextTs = ts;
      } else if (isDelta(record, "reasoning-delta", record.payload.text)) {
        if (entry.firstReasoningTs === null) entry.firstReasoningTs = ts;
        entry.lastReasoningTs = ts;
      }
      continue;
    }
    if (record.type === "model/response") {
      if (isCompaction(record)) continue;
      const entry = stateOf(states, stepId);
      touch(entry, record);
      const usage = usageFromResponse(record.payload);
      entry.responseTs = tsOf(record);
      entry.finalized = true;
      if (usage !== null) {
        entry.output = usage.output;
        entry.reasoning = reasoningOf(record.payload);
      }
      continue;
    }
    if (record.type === "step/end") {
      const entry = states.get(stepId);
      if (entry !== undefined) {
        entry.finalized = true;
        touch(entry, record);
      }
    }
  }
  return states;
}

function secondsBetween(first: number | null, last: number | null): number {
  if (first === null || last === null) return 0;
  return (last - first) / 1000;
}

/** 每个步的末速率；流式中 running=true 且速率为 null。纯压缩事务不产出条目。 */
export function stepSpeeds(records: readonly EventRecord[]): Map<string, StepSpeed> {
  const speeds = new Map<string, StepSpeed>();
  for (const [stepId, entry] of walkSteps(records)) {
    if (!entry.finalized) {
      speeds.set(stepId, { tokensPerSecond: null, running: true });
      continue;
    }
    const first = entry.firstChunkTs ?? entry.requestTs;
    const last = entry.lastChunkTs ?? entry.responseTs;
    const seconds = secondsBetween(first, last);
    const tokensPerSecond =
      entry.output > 0 && seconds > 0 ? Math.round(entry.output / seconds) : null;
    speeds.set(stepId, { tokensPerSecond, running: false });
  }
  return speeds;
}

export interface RateView {
  /** 最近一个定稿步的总输出速率；不可算时为 null。 */
  output: number | null;
  /** 思考速率；只有 reasoning_tokens>0 且思考/正文两类 delta 都有首末边界时才非 null。 */
  reasoning: number | null;
  /** 正文速率；与 reasoning 同时非 null 才表示分列。 */
  text: number | null;
  running: boolean;
  step_id: string | null;
}

/** composer 常驻速率：最近一个定稿步；流式中只给 running。 */
export function latestRate(records: readonly EventRecord[]): RateView | null {
  let latest: [string, StepState] | null = null;
  for (const entry of walkSteps(records)) {
    if (latest === null || entry[1].lastSeq > latest[1].lastSeq) latest = entry;
  }
  if (latest === null) return null;
  const [stepId, entry] = latest;
  if (!entry.finalized) {
    return { output: null, reasoning: null, text: null, running: true, step_id: stepId };
  }
  const totalSeconds = secondsBetween(
    entry.firstChunkTs ?? entry.requestTs,
    entry.lastChunkTs ?? entry.responseTs,
  );
  const output =
    entry.output > 0 && totalSeconds > 0 ? Math.round(entry.output / totalSeconds) : null;
  let reasoning: number | null = null;
  let text: number | null = null;
  if (entry.reasoning > 0) {
    const reasoningSeconds = secondsBetween(entry.firstReasoningTs, entry.lastReasoningTs);
    const textSeconds = secondsBetween(entry.firstTextTs, entry.lastTextTs);
    if (reasoningSeconds > 0 && textSeconds > 0) {
      reasoning = Math.round(entry.reasoning / reasoningSeconds);
      text = Math.round(Math.max(entry.output - entry.reasoning, 0) / textSeconds);
    }
  }
  return { output, reasoning, text, running: false, step_id: stepId };
}

export interface RateSummary {
  /** 已定稿步的 output 之和 ÷ 各步生成秒数之和；不可算时为 null。 */
  tokensPerSecond: number | null;
  tokens: number;
  seconds: number;
  /** 参与计算的定稿步数。 */
  steps: number;
  /** 还有未定稿的步：速率可能随下一帧变大，界面据此决定显示「…」。 */
  running: boolean;
}

function summarizeRates(states: Iterable<StepState>): RateSummary {
  let tokens = 0;
  let seconds = 0;
  let steps = 0;
  let running = false;
  for (const entry of states) {
    if (!entry.finalized) {
      running = true;
      continue;
    }
    if (entry.output <= 0) continue;
    const span = secondsBetween(
      entry.firstChunkTs ?? entry.requestTs,
      entry.lastChunkTs ?? entry.responseTs,
    );
    if (span <= 0) continue;
    tokens += entry.output;
    seconds += span;
    steps += 1;
  }
  return {
    tokensPerSecond: tokens > 0 && seconds > 0 ? Math.round(tokens / seconds) : null,
    tokens,
    seconds,
    steps,
    running,
  };
}

/**
 * 整个会话的总平均输出速率：各定稿步 output 之和 ÷ 各步生成秒数之和。
 * 与 `latestRate`（最近一步）是两个口径；工具等待与步间空隙不进分母，
 * 否则长任务会把速率稀释成「看起来变慢」。
 */
export function sessionRate(records: readonly EventRecord[]): RateSummary {
  return summarizeRates(walkSteps(records).values());
}

/** 按 seq 区间（一次交互）汇总速率：步按最后一个记录落在哪个区间归档。 */
export function rateRanges(
  records: readonly EventRecord[],
  ranges: readonly { start: number; end: number }[],
): RateSummary[] {
  const buckets: StepState[][] = ranges.map(() => []);
  for (const entry of walkSteps(records).values()) {
    const index = ranges.findIndex(
      (range) => entry.lastSeq >= range.start && entry.lastSeq <= range.end,
    );
    if (index >= 0) buckets[index].push(entry);
  }
  return buckets.map((states) => summarizeRates(states));
}

export interface TtftSummary {
  /** 已完成步的 TTFT 均值（毫秒，四舍五入）；没有样本时为 null。 */
  ms: number | null;
  /** 参与均值的步数。 */
  samples: number;
  /** 还有未定稿的步：均值会随下一帧变化，界面据此显示「…」。 */
  running: boolean;
}

/**
 * 会话内已完成回合的 TTFT 均值：每步从 `model/request` 到该步首个 `assistant/chunk`
 * 的墙钟差。缺任一端、或首个 chunk 早于请求（时钟回拨）的步不进样本。
 * 未定稿的步只置 `running`，不把「还没到首块」的空缺算成 0。
 */
export function sessionTtft(records: readonly EventRecord[]): TtftSummary {
  let total = 0;
  let samples = 0;
  let running = false;
  for (const entry of walkSteps(records).values()) {
    if (!entry.finalized) {
      running = true;
      continue;
    }
    if (entry.requestTs === null || entry.firstChunkTs === null) continue;
    const ms = entry.firstChunkTs - entry.requestTs;
    if (ms < 0) continue;
    total += ms;
    samples += 1;
  }
  return { ms: samples > 0 ? Math.round(total / samples) : null, samples, running };
}

/** TTFT 文案：千位内按毫秒，超过 1 秒换秒并保留 1 位小数。 */
export function ttftText(ms: number): string {
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`;
}

export interface TurnUsage {
  turn_id: string;
  /** 1-based，按 `turn/start` 出现顺序。 */
  index: number;
  step_ids: string[];
  steps: StepUsage[];
  total: Usage;
  reasoning: number;
  /** 该轮每个 `step/start` 都有响应；压缩没有独立 step/start，不参与。 */
  complete: boolean;
}

interface TurnDraft {
  turn_id: string;
  index: number;
  step_ids: string[];
  per_step: Map<string, StepUsage>;
}

/** 按轮汇总：以 `turn/start` 分轮、`step_id` 归步，同键后写替换（与 `collectUsage` 同构）。 */
/** 轮计数：`turn/start` 条数，按 `payload.turn_id` 去重（缺字段按出现顺序编号，同 `turnUsage` 兜底）。 */
export function turnCount(records: readonly EventRecord[]): number {
  const seen = new Set<string>();
  let seenStarts = 0;
  for (const record of records) {
    if (record.type !== "turn/start") continue;
    seenStarts += 1;
    const raw = record.payload.turn_id;
    seen.add(typeof raw === "string" && raw !== "" ? raw : `#${seenStarts}`);
  }
  return seen.size;
}

/** 四桶合计（token）：输入未缓存 + 缓存读 + 缓存写 + 输出。 */
export function usageSum(usage: Usage): number {
  return usage.input_uncached + usage.cache_read + usage.cache_write + usage.output;
}

/** 动作行行尾的消耗文案：千位内原样、万位内带逗号、再大用 k / m。 */
export function formatTokens(tokens: number): string {
  if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(1).replace(/\.0$/, "")}m tokens`;
  if (tokens >= 10_000) return `${(tokens / 1000).toFixed(1).replace(/\.0$/, "")}k tokens`;
  return `${tokens.toLocaleString("en-US")} tokens`;
}

export interface TurnUsageRange {
  /** 轮起点（`turn/start` 的 seq）。 */
  start: number;
  /** 轮终点：下一轮 `turn/start` 之前，或最后一条记录。 */
  end: number;
  usage: TurnUsage;
}

/**
 * 把每轮的 usage 挂到 seq 区间上，供「这条助手消息属于哪一轮」的查找；
 * 没有 step 的空轮不产出区间（`turnUsage` 已过滤）。
 */
export function turnUsageRanges(records: readonly EventRecord[]): TurnUsageRange[] {
  const turns = turnUsage(records);
  const byId = new Map(turns.map((turn) => [turn.turn_id, turn]));
  const ranges: TurnUsageRange[] = [];
  let current: TurnUsage | null = null;
  let start = 0;
  let seen = 0;
  for (const record of records) {
    if (record.type !== "turn/start") continue;
    if (current !== null) ranges.push({ start, end: record.seq - 1, usage: current });
    seen += 1;
    const raw = record.payload.turn_id;
    const turnId = typeof raw === "string" && raw !== "" ? raw : `#${seen}`;
    current = byId.get(turnId) ?? null;
    start = record.seq;
  }
  if (current !== null) {
    ranges.push({ start, end: records.at(-1)?.seq ?? start, usage: current });
  }
  return ranges;
}

/** 某条记录（如助手消息）落在哪一轮：用于行尾显示该轮 token 消耗。 */
export function turnUsageAt(
  ranges: readonly TurnUsageRange[],
  seq: number,
): TurnUsage | null {
  for (const range of ranges) {
    if (seq >= range.start && seq <= range.end) return range.usage;
  }
  return null;
}

/** 缓存命中率文案：cache_read / (input_uncached + cache_read + cache_write) × 100，四舍五入保留 1 位小数；分母 0 记 0.0%。 */
export function cacheHitRateText(total: Usage): string {
  const denominator = total.input_uncached + total.cache_read + total.cache_write;
  const pct = denominator === 0 ? 0 : Math.round((total.cache_read / denominator) * 1000) / 10;
  return `${pct.toFixed(1)}%`;
}

export function turnUsage(records: readonly EventRecord[]): TurnUsage[] {
  const drafts: TurnDraft[] = [];
  const owner = new Map<string, TurnDraft | null>();
  let current: TurnDraft | null = null;
  for (const record of records) {
    if (record.type === "turn/start") {
      const raw = record.payload.turn_id;
      const turnId = typeof raw === "string" && raw !== "" ? raw : `#${drafts.length + 1}`;
      current = {
        turn_id: turnId,
        index: drafts.length + 1,
        step_ids: [],
        per_step: new Map(),
      };
      drafts.push(current);
      continue;
    }
    if (record.type === "step/start") {
      const stepId = record.payload.step_id;
      if (typeof stepId !== "string") continue;
      owner.set(stepId, current);
      if (current !== null) current.step_ids.push(stepId);
      continue;
    }
    if (record.type !== "model/response") continue;
    const stepId = record.payload.step_id;
    if (typeof stepId !== "string") continue;
    const usage = usageFromResponse(record.payload);
    if (usage === null) continue;
    const turn = owner.get(stepId);
    if (turn === null || turn === undefined) continue;
    turn.per_step.set(stepId, {
      step_id: stepId,
      usage,
      reasoning: reasoningOf(record.payload),
    });
  }
  return drafts
    .filter((draft) => draft.step_ids.length > 0)
    .map((draft) => {
      const steps = draft.step_ids
        .map((stepId) => draft.per_step.get(stepId))
        .filter((step): step is StepUsage => step !== undefined);
      let total = ZERO;
      let reasoning = 0;
      for (const step of steps) {
        total = plus(total, step.usage);
        reasoning += step.reasoning;
      }
      return {
        turn_id: draft.turn_id,
        index: draft.index,
        step_ids: draft.step_ids,
        steps,
        total,
        reasoning,
        complete: steps.length === draft.step_ids.length,
      };
    });
}

export interface CsvInput {
  sessionId: string;
  report: UsageReport;
  turns: readonly TurnUsage[];
}

function csvCell(value: string): string {
  return /[",\n\r]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

function csvRow(
  scope: string,
  id: string,
  index: string,
  usage: Usage,
  reasoning: number,
): string {
  return [
    scope,
    csvCell(id),
    index,
    String(usage.input_uncached),
    String(usage.cache_read),
    String(usage.cache_write),
    String(usage.output),
    String(reasoning),
  ].join(",");
}

/** 固定八列；步→轮→总计。总计取全部步行之和（含孤步），不取轮和。 */
export function usageCsv(input: CsvInput): string {
  const rows = ["scope,id,index,input_uncached,cache_read,cache_write,output,reasoning"];
  input.report.steps.forEach((step, position) => {
    rows.push(csvRow("step", step.step_id, String(position + 1), step.usage, step.reasoning));
  });
  for (const turn of input.turns) {
    rows.push(csvRow("turn", turn.turn_id, String(turn.index), turn.total, turn.reasoning));
  }
  rows.push(csvRow("total", input.sessionId, "", input.report.total, input.report.reasoning));
  return rows.join("\n");
}
