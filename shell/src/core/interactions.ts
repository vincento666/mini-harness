import { formatElapsed } from "./elapsed";
import type { EventRecord } from "./events";
import { normalizePath } from "./files";
import type { CanvasEntry } from "./groups";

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
        if (isHumanInput(record)) state.current = null;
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
        break;
      }
      default:
        break;
    }
  }
  return views;
}

export interface InteractionMetric {
  key: "turns" | "steps" | "toolCalls" | "files" | "io" | "elapsed";
  text: string;
}

/** 总标题上的指标：轮次、步骤、工具调用、修改文件、读写命令、总用时。 */
export function interactionMeta(view: InteractionView, nowMs: number): InteractionMetric[] {
  const metrics = view.metrics;
  const started = metrics.startedAt === null ? Number.NaN : Date.parse(metrics.startedAt);
  const ended =
    metrics.endedAt === null ? nowMs : Number.isNaN(Date.parse(metrics.endedAt)) ? nowMs : Date.parse(metrics.endedAt);
  const duration = Number.isNaN(started) ? 0 : Math.max(0, ended - started);
  return [
    { key: "turns", text: `${metrics.turns} 轮` },
    { key: "steps", text: `${metrics.steps} 步` },
    { key: "toolCalls", text: `${metrics.toolCalls} 次工具调用` },
    { key: "files", text: `${metrics.editedFiles} 个文件` },
    { key: "io", text: `读 ${metrics.reads} · 写 ${metrics.writes} · 命令 ${metrics.commands}` },
    { key: "elapsed", text: formatElapsed(duration) },
  ];
}

export interface InteractionSegment {
  view: InteractionView | null;
  /** 交互的触发行（人类消息）：始终可见，不进总标题。 */
  before: CanvasEntry[];
  /** 收进总标题的执行内容。 */
  body: CanvasEntry[];
  /** 结束后留在总标题外的最终总结正文。 */
  after: CanvasEntry[];
}

function seqOf(entry: CanvasEntry): number | null {
  return entry.kind === "group-footer" ? entry.view.seq : entry.row.seq;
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
  const tail = segment.body[segment.body.length - 1];
  if (
    tail !== undefined &&
    tail.kind === "row" &&
    tail.row.kind === "message" &&
    tail.row.role === "assistant"
  ) {
    segment.after.push(segment.body.pop() as CanvasEntry);
  }
}

/** 画布条目按交互切段；条目与交互靠 `seq` 区间对齐。 */
export function segmentInteractions(
  entries: readonly CanvasEntry[],
  views: readonly InteractionView[],
): InteractionSegment[] {
  const segments: InteractionSegment[] = [];
  let state: InteractionSegment = { view: null, before: [], body: [], after: [] };
  const flush = () => {
    if (state.view === null && state.body.length === 0) return;
    segments.push(state);
    state = { view: null, before: [], body: [], after: [] };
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
