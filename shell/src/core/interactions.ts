import type { EventRecord } from "./events";
import type { CanvasEntry } from "./groups";
import { stopLabelOf } from "./groups";

/**
 * 交互（一次人类输入 → 最终 stop）的聚合。
 *
 * 只负责「把画布条目切成一次交互」与收口判断；过程统计（轮/步/工具/文件/速率）
 * 已经收口到轮级 `TurnGroupRow`，这里不再维护第二套指标。
 */
export interface InteractionView {
  index: number;
  startSeq: number;
  endSeq: number;
  running: boolean;
  /** 新用户消息抢先开启下一交互：上一个容器收口并标中断。 */
  interrupted: boolean;
  /** 最后收尾轮的内核 `turn/end.stop_reason`。 */
  stopReason: string | null;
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

function freshView(index: number, startSeq: number): InteractionView {
  return {
    index,
    startSeq,
    endSeq: startSeq,
    running: true,
    interrupted: false,
    stopReason: null,
  };
}

/**
 * durable 记录 → 交互视图。人类输入开新交互；goal 注入轮次并入当前交互；
 * 没有 `user/message` 的轮（`run` 入口）自成一段。
 */
export function deriveInteractions(records: readonly EventRecord[]): InteractionView[] {
  const views: InteractionView[] = [];
  const state: { current: InteractionView | null } = { current: null };
  let pendingStart: { startSeq: number } | null = null;
  let decided = false;

  const openTurn = () => {
    if (pendingStart === null) return;
    if (state.current === null) {
      state.current = freshView(views.length + 1, pendingStart.startSeq);
      views.push(state.current);
    } else {
      state.current.running = true;
    }
    state.current.endSeq = pendingStart.startSeq;
    pendingStart = null;
    decided = true;
  };

  for (const record of records) {
    if (record.type === "turn/start") {
      pendingStart = { startSeq: record.seq };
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
    current.endSeq = record.seq;
    if (record.type === "turn/end") {
      current.running = false;
      current.stopReason =
        typeof record.payload.stop_reason === "string" ? record.payload.stop_reason : null;
    }
  }
  return views;
}

export interface InteractionSegment {
  view: InteractionView | null;
  /** 交互的触发行（人类消息）：始终可见，不进过程容器。 */
  before: CanvasEntry[];
  /** 交互的执行内容。 */
  body: CanvasEntry[];
  /** 结束后留在过程容器外的最终总结正文。 */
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
      return entry.view.seq;
    case "group-child":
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
  // 错误横幅是安全信号，不能跟着过程一起收起：留在过程容器外面。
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
