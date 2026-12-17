import type { EventRecord } from "./events";
import { normalizePath } from "./files";
import type { CanvasEntry } from "./groups";
import { stopLabelOf } from "./groups";

/**
 * 交互（一次人类输入 → 最终 stop）的聚合。
 *
 * 内核是 session → turn → step：一个 turn 内多个 step（每个 step = 一次 model 请求 + 一批
 * 工具），下一 turn 只在目标续跑时才有。所以一次交互是 1..n 个 kernel turn，goal 轮次并入
 * 同一次交互；指标全部按 kernel 事件算，`turn/start` 数轮、`step/start` 数步。
 */
export interface InteractionMetrics {
  turns: number;
  steps: number;
  toolCalls: number;
  editedFiles: number;
  reads: number;
  writes: number;
  commands: number;
  startedAt: string | null;
  endedAt: string | null;
}

export interface InteractionView {
  index: number;
  startSeq: number;
  endSeq: number;
  running: boolean;
  /** 新用户消息抢先开启下一交互：上一个容器收口并标中断。 */
  interrupted: boolean;
  /** 最后收尾轮的内核 `turn/end.stop_reason`。 */
  stopReason: string | null;
  metrics: InteractionMetrics;
}

const INJECTED_SOURCES = new Set(["workspace-instructions", "skill-catalog"]);

/** 轮首那条 `user/message` 是不是人打的：注入来源与 goal 轮次都不算。 */
function isHumanInput(record: EventRecord): boolean {
  const source = record.payload.source;
  if (typeof source === "string") return !INJECTED_SOURCES.has(source);
  if (typeof source === "object" && source !== null) {
    return (source as Record<string, unknown>).kind !== "goal";
  }
  return true;
}

function argPath(args: unknown): string | null {
  if (typeof args !== "object" || args === null) return null;
  const record = args as Record<string, unknown>;
  const value = record.file_path ?? record.path;
  return typeof value === "string" && value !== "" ? normalizePath(value) : null;
}

function freshView(index: number, startSeq: number, ts: string): InteractionView {
  return {
    index,
    startSeq,
    endSeq: startSeq,
    running: true,
    interrupted: false,
    stopReason: null,
    metrics: {
      turns: 1,
      steps: 0,
      toolCalls: 0,
      editedFiles: 0,
      reads: 0,
      writes: 0,
      commands: 0,
      startedAt: ts,
      endedAt: null,
    },
  };
}

/**
 * durable 记录 → 交互视图。人类输入开新交互；goal 注入轮次并入当前交互；
 * 没有 `user/message` 的轮（`run` 入口）自成一段。
 */
export function deriveInteractions(records: readonly EventRecord[]): InteractionView[] {
  const views: InteractionView[] = [];
  const edited = new Set<string>();
  const editCalls = new Map<string, string>();
  const state: { current: InteractionView | null } = { current: null };
  let pendingStart: { startSeq: number; ts: string } | null = null;
  let decided = false;

  const openTurn = () => {
    if (pendingStart === null) return;
    if (state.current === null) {
      state.current = freshView(views.length + 1, pendingStart.startSeq, pendingStart.ts);
      views.push(state.current);
      edited.clear();
      editCalls.clear();
    } else {
      state.current.metrics.turns += 1;
      state.current.running = true;
    }
    state.current.endSeq = pendingStart.startSeq;
    pendingStart = null;
    decided = true;
  };

  for (const record of records) {
    if (record.type === "turn/start") {
      pendingStart = { startSeq: record.seq, ts: record.ts };
      decided = false;
      continue;
    }
    if (record.type === "user/message") {
      if (!decided) {
        // 人打的这条消息开启新交互；注入与 goal 轮次沿用当前交互。
        if (isHumanInput(record)) {
          // 上一个交互还在跑就来了新消息：先收口并标中断，别把两批 turn 混在一起。
          if (state.current !== null && state.current.running) {
            state.current.running = false;
            state.current.interrupted = true;
          }
          state.current = null;
        }
        openTurn();
      }
      continue;
    }
    if (!decided) openTurn();
    const current = state.current;
    if (current === null) continue;
    const metrics: InteractionMetrics = current.metrics;
    current.endSeq = record.seq;

    switch (record.type) {
      case "step/start": {
        metrics.steps += 1;
        break;
      }
      case "tool/call": {
        metrics.toolCalls += 1;
        const name = record.payload.name;
        const callId = record.payload.tool_call_id;
        if (typeof callId === "string") {
          const path = argPath(record.payload.arguments);
          if ((name === "write" || name === "edit") && path !== null) editCalls.set(callId, path);
        }
        if (name === "read") metrics.reads += 1;
        else if (name === "write" || name === "edit") metrics.writes += 1;
        else if (name === "bash") metrics.commands += 1;
        break;
      }
      case "tool/result": {
        const callId = record.payload.tool_call_id;
        if (typeof callId !== "string" || record.payload.outcome !== "OK") break;
        const path = editCalls.get(callId);
        if (path === undefined) break;
        edited.add(path);
        metrics.editedFiles = edited.size;
        break;
      }
      case "turn/end": {
        metrics.endedAt = record.ts;
        current.running = false;
        current.stopReason =
          typeof record.payload.stop_reason === "string" ? record.payload.stop_reason : null;
        break;
      }
      default:
        break;
    }
  }
  return views;
}

export interface InteractionMetric {
  key: "turns" | "steps" | "toolCalls" | "files" | "io";
  text: string;
}

/** 一次交互的墙钟用时：未收口时取当前时钟，坏值按 0。 */
export function interactionDurationMs(view: InteractionView, nowMs: number): number {
  const { startedAt, endedAt } = view.metrics;
  const started = startedAt === null ? Number.NaN : Date.parse(startedAt);
  const ended =
    endedAt === null ? nowMs : Number.isNaN(Date.parse(endedAt)) ? nowMs : Date.parse(endedAt);
  return Number.isNaN(started) ? 0 : Math.max(0, ended - started);
}

/** 总标题上的指标：轮次、步骤、工具调用、修改文件、读写命令（用时在标题文案里）。 */
export function interactionMeta(view: InteractionView): InteractionMetric[] {
  const metrics = view.metrics;
  return [
    { key: "turns", text: `${metrics.turns} 轮` },
    { key: "steps", text: `${metrics.steps} 步` },
    { key: "toolCalls", text: `${metrics.toolCalls} 次工具调用` },
    { key: "files", text: `${metrics.editedFiles} 个文件` },
    { key: "io", text: `读 ${metrics.reads} · 写 ${metrics.writes} · 命令 ${metrics.commands}` },
  ];
}

/** 收起态同一行只留需求点名的两项（用时已在标题文案里），避免 720 下折成两行。 */
export function interactionSummaryMeta(view: InteractionView): InteractionMetric[] {
  return interactionMeta(view).filter((metric) => metric.key === "toolCalls" || metric.key === "files");
}

export interface InteractionSegment {
  view: InteractionView | null;
  /** 交互的触发行（人类消息）：始终可见，不进总标题。 */
  before: CanvasEntry[];
  /** 收进总标题的执行内容。 */
  body: CanvasEntry[];
  /** 结束后留在总标题外的最终总结正文。 */
  after: CanvasEntry[];
  /** 没有最终总结时的状态行：放在总结位置，不硬造一段正文。 */
  status: string | null;
}

/** 最后一步 `model/response` 没有工具调用、轮正常收口，才算有最终总结。 */
export function hasFinalSummary(view: InteractionView): boolean {
  return !view.running && (view.stopReason === null || view.stopReason === "MODEL_COMPLETED");
}

function seqOf(entry: CanvasEntry): number | null {
  switch (entry.kind) {
    case "group-footer":
    case "step-footer":
      return entry.view.seq;
    case "group-child":
    case "step-child":
    case "row":
      return entry.row.seq;
  }
}

function takeArtifacts(segment: InteractionSegment): CanvasEntry[] {
  const artifacts: CanvasEntry[] = [];
  segment.body = segment.body.filter((entry) => {
    if (entry.kind === "row" && entry.row.kind === "artifact") {
      artifacts.push(entry);
      return false;
    }
    return true;
  });
  return artifacts;
}

function splitSegment(segment: InteractionSegment): void {
  if (segment.view === null) {
    segment.before = segment.body;
    segment.body = [];
    return;
  }
  while (segment.body.length > 0) {
    const head = segment.body[0];
    if (head.kind !== "row" || head.row.kind !== "message" || head.row.role !== "user") break;
    segment.before.push(segment.body.shift() as CanvasEntry);
  }
  if (segment.view.running) return;
  // 错误横幅是安全信号，不能跟着过程一起收起：留在总标题外面。
  const kept: CanvasEntry[] = [];
  segment.body = segment.body.filter((entry) => {
    if (entry.kind !== "row") return true;
    if (entry.row.kind !== "error" && entry.row.kind !== "context-error") return true;
    kept.push(entry);
    return false;
  });
  segment.after.push(...kept);
  if (!hasFinalSummary(segment.view)) {
    // 异常收口：最后那段正文算过程内容，总结位置只给状态行。
    segment.status = `没有最终总结：本轮以「${stopLabelOf(segment.view.stopReason)}」收口`;
    return;
  }
  // 交付物卡片跟在总结正文末尾（UAT-B12b）：先从过程里摘出来，再认哪条是总结，
  // 免得「先出正文后出卡片」时把卡片误当成本轮最后一条正文。
  const artifacts = takeArtifacts(segment);
  const tail = segment.body[segment.body.length - 1];
  if (
    tail !== undefined &&
    tail.kind === "row" &&
    tail.row.kind === "message" &&
    tail.row.role === "assistant"
  ) {
    segment.after.push(segment.body.pop() as CanvasEntry);
  }
  segment.after.push(...artifacts);
}

/** 落盘 `turn/end` 之后等这么久再自动折叠：目标续轮会在这期间再开 `turn/start`。 */
export const COLLAPSE_GRACE_MS = 500;

export type CollapseAction = "none" | "open" | "defer" | "collapse";

/**
 * 结束后的折叠决策：新一轮开跑就回到默认展开（并取消待折叠）；刚收口则延后折叠；
 * 目标 `phase` 已是 complete 时立即折叠。
 */
export function collapseAction(
  previousRunning: boolean | undefined,
  running: boolean,
  deferred: boolean,
  goalDone: boolean,
): CollapseAction {
  if (running) return deferred || previousRunning === false ? "open" : "none";
  if (previousRunning === true) return goalDone ? "collapse" : "defer";
  return "none";
}

/** 画布条目按交互切段；条目与交互靠 `seq` 区间对齐。 */
export function segmentInteractions(
  entries: readonly CanvasEntry[],
  views: readonly InteractionView[],
): InteractionSegment[] {
  const segments: InteractionSegment[] = [];
  let state: InteractionSegment = { view: null, before: [], body: [], after: [], status: null };
  const flush = () => {
    if (state.view === null && state.body.length === 0) return;
    segments.push(state);
    state = { view: null, before: [], body: [], after: [], status: null };
  };
  for (const entry of entries) {
    const seq = seqOf(entry);
    const view =
      seq === null ? null : (views.find((item) => seq >= item.startSeq && seq <= item.endSeq) ?? null);
    if ((view?.index ?? null) !== (state.view?.index ?? null)) flush();
    state.view = view;
    state.body.push(entry);
  }
  flush();
  for (const segment of segments) splitSegment(segment);
  return segments;
}
