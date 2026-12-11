import type { EventRecord } from "./events";
import { compactionSummaries } from "./compaction";
import type { TurnGroupRow } from "./groups";
import type { ProjectionState } from "./reduce";
import {
  applyChunk,
  finalizeStep,
  reasoningOfBlocks,
  streamText,
  textOfBlocks,
  type StreamTable,
} from "./stream";
import { applyToolResult, buildToolCard, type ToolCard } from "./tools";

/** 画布行：S0 只有轮分隔、消息与错误，S1 加流式正文/思考。 */
export type TranscriptRow =
  | TurnGroupRow
  | { kind: "turn"; turn: number; seq: number }
  | {
      kind: "message";
      role: "user" | "assistant";
      text: string;
      seq: number | null;
      interrupted: boolean;
      /** 只出现在未定稿的流式行上；定稿后移除该字段。 */
      streaming?: boolean;
    }
  | { kind: "reasoning"; text: string; running: boolean; seq: number }
  | { kind: "tool"; card: ToolCard; seq: number }
  | { kind: "goal-round"; round: number; cap: number | null; seq: number }
  | { kind: "artifact"; path: string; title: string; seq: number }
  | { kind: "attempt"; text: string; seq: number }
  | { kind: "retry"; attempt: number; state: "retried"; seq: number }
  | {
      kind: "task-summary";
      durationS: number | null;
      steps: number;
      toolCalls: number;
      stats: ProcessStats;
      seq: number;
      running: boolean;
      startedAt: string | null;
    }
  | { kind: "error"; code: string; text: string; seq: number }
  | {
      kind: "compaction";
      seq: number;
      start: number | null;
      end: number | null;
      count: number | null;
      tokensBefore: number | null;
      tokensAfter: number | null;
      summary: string | null;
      expandable: boolean;
    }
  | { kind: "context-error"; seq: number; code: string; detail: string };

export interface ProcessStats {
  editedFiles: number;
  readFiles: number;
  commands: number;
}

interface ProvisionalRows {
  message?: Extract<TranscriptRow, { kind: "message" }>;
  reasoning?: Extract<TranscriptRow, { kind: "reasoning" }>;
}

/** 首屏 snapshot 基线：只用于回放追平前的骨架，追平后原子丢弃。 */
export interface Baseline {
  lastSeq: number;
  rows: TranscriptRow[];
}

export interface CanvasView {
  source: "snapshot" | "projection";
  rows: TranscriptRow[];
  foldedTurns: number;
}

const INJECTED_SOURCES = new Set(["workspace-instructions", "skill-catalog"]);

function textOf(record: EventRecord): string {
  const blocks = record.payload.blocks;
  if (Array.isArray(blocks)) {
    const texts = blocks
      .filter(
        (block): block is { type: "text"; text: string } =>
          typeof block === "object" &&
          block !== null &&
          (block as Record<string, unknown>).type === "text" &&
          typeof (block as Record<string, unknown>).text === "string",
      )
      .map((block) => block.text);
    if (texts.length > 0) return texts.join("\n");
  }
  const content = record.payload.content;
  return typeof content === "string" ? content : "";
}

/**
 * 首屏 snapshot → 画布骨架。只留对话角色，system / tool 不进画布；
 * 追平 `lastSeq` 之前显示它，追平后由 `visibleCanvas` 原子切换到回放投影。
 */
export function snapshotRows(messages: readonly unknown[]): TranscriptRow[] {
  const rows: TranscriptRow[] = [];
  for (const message of messages) {
    if (typeof message !== "object" || message === null) continue;
    const { role, content } = message as Record<string, unknown>;
    if (role !== "user" && role !== "assistant") continue;
    if (typeof content !== "string" || content === "") continue;
    rows.push({ kind: "message", role, text: content, seq: null, interrupted: false });
  }
  return rows;
}

/** 画布的唯一取数口径：回放未追平基线时显示基线，追平后只显示 reducer 投影。 */
export function visibleCanvas(
  projection: ProjectionState,
  baseline: Baseline | null,
  fold: boolean,
): CanvasView {
  if (baseline !== null && projection.lastSeq < baseline.lastSeq) {
    return { source: "snapshot", rows: baseline.rows, foldedTurns: 0 };
  }
  return {
    source: "projection",
    rows: transcript(projection.records, fold),
    foldedTurns: projection.foldedTurns,
  };
}

/** 过程行：只在「任务头 + 消息 + 回答」视图里被收起的那几类。 */
function isProcessRow(row: TranscriptRow): boolean {
  return (
    row.kind === "turn" ||
    row.kind === "reasoning" ||
    row.kind === "tool" ||
    row.kind === "attempt" ||
    row.kind === "retry"
  );
}

/**
 * durable 记录 → 画布行。只做展示投影，不移动游标、不写日志。
 *
 * 任务是**整个会话**：所有轮的过程行由一个「已完成 / 进行中」头统一收起，
 * 头永远在各行最前（`fold` 为真时收起过程行，为假时全显）。用户消息与助手回答
 * 不受折叠影响；工具卡自身的展开状态是组件本地状态，不随任务头联动。
 */
export function transcript(
  records: readonly EventRecord[],
  fold = false,
): TranscriptRow[] {
  let rows: TranscriptRow[] = [];
  let turn = 0;
  let firstStartTs: string | null = null;
  let openStartTs: string | null = null;
  let lastEndTs: string | null = null;
  /** 已结束各轮的 `turn/end` 计数 + 当前未结束轮的实时计数。 */
  let closedSteps = 0;
  let closedToolCalls = 0;
  let openSteps = 0;
  let openToolCalls = 0;
  /** 当前未结束轮在 `rows` 里的起点：进行中的过程行不收起，收起的只有已办完的。 */
  let openStartIndex = 0;
  const edited = new Set<string>();
  let reads = 0;
  let commands = 0;
  const streams: StreamTable = new Map();
  const finalSteps = new Set<string>();
  const provisional = new Map<string, ProvisionalRows>();
  const attemptRows = new Map<string, Extract<TranscriptRow, { kind: "attempt" }>>();
  const retryAttempts = new Map<string, number>();
  const toolRows = new Map<string, Extract<TranscriptRow, { kind: "tool" }>>();
  const goalCaps = new Map<number, number>();
  let latestGoalCap: number | null = null;
  const compactions = new Map(
    compactionSummaries(records).map((view) => [view.seq, view]),
  );

  for (const record of records) {
    switch (record.type) {
      case "turn/start":
        turn += 1;
        if (firstStartTs === null) firstStartTs = record.ts;
        openStartTs = record.ts;
        openSteps = 0;
        openToolCalls = 0;
        openStartIndex = rows.length;
        rows.push({ kind: "turn", turn, seq: record.seq });
        break;
      case "assistant/chunk": {
        applyChunk(streams, record);
        const stepId = record.payload.step_id;
        if (typeof stepId !== "string" || finalSteps.has(stepId)) break;
        const { text, reasoning } = streamText(streams, stepId);
        const slot = provisional.get(stepId) ?? {};
        if (reasoning !== "") {
          if (slot.reasoning === undefined) {
            slot.reasoning = { kind: "reasoning", text: reasoning, running: true, seq: record.seq };
            rows.push(slot.reasoning);
          } else {
            slot.reasoning.text = reasoning;
          }
        }
        if (text !== "") {
          if (slot.message === undefined) {
            slot.message = {
              kind: "message",
              role: "assistant",
              text,
              seq: record.seq,
              interrupted: false,
              streaming: true,
            };
            rows.push(slot.message);
          } else {
            slot.message.text = text;
          }
        }
        provisional.set(stepId, slot);
        break;
      }
      case "user/message": {
        const source = record.payload.source;
        if (typeof source === "string" && INJECTED_SOURCES.has(source)) break;
        if (typeof source === "object" && source !== null) {
          const typed = source as Record<string, unknown>;
          if (typed.kind === "goal" && typeof typed.round === "number") {
            const revision = typeof typed.revision === "number" ? typed.revision : null;
            const cap =
              revision === null ? latestGoalCap : (goalCaps.get(revision) ?? latestGoalCap);
            rows.push({ kind: "goal-round", round: typed.round, cap, seq: record.seq });
            break;
          }
        }
        rows.push({
          kind: "message",
          role: "user",
          text: textOf(record),
          seq: record.seq,
          interrupted: false,
        });
        break;
      }
      case "goal/updated": {
        const goal = record.payload.goal;
        if (typeof goal === "object" && goal !== null) {
          const typed = goal as Record<string, unknown>;
          if (typeof typed.revision === "number" && typeof typed.max_rounds === "number") {
            goalCaps.set(typed.revision, typed.max_rounds);
            latestGoalCap = typed.max_rounds;
          }
        }
        break;
      }
      case "present/artifact": {
        const path = record.payload.path;
        const title = record.payload.title;
        if (typeof path === "string" && path !== "") {
          rows.push({
            kind: "artifact",
            path,
            title: typeof title === "string" && title !== "" ? title : path,
            seq: record.seq,
          });
        }
        break;
      }
      case "model/retry": {
        const stepId = record.payload.step_id;
        if (typeof stepId !== "string") break;
        const attempt = typeof record.payload.attempt === "number" ? record.payload.attempt : 1;
        retryAttempts.set(stepId, attempt);
        break;
      }
      case "model/attempt": {
        const stepId = record.payload.step_id;
        if (typeof stepId !== "string") break;
        const existing = attemptRows.get(stepId);
        const partial = Array.isArray(record.payload.partial_blocks)
          ? textOfBlocks(record.payload.partial_blocks)
          : "";
        if (existing !== undefined) {
          const index = rows.indexOf(existing);
          if (index >= 0) rows.splice(index, 1);
          attemptRows.delete(stepId);
        }
        if (partial !== "") {
          const row = { kind: "attempt" as const, text: partial, seq: record.seq };
          rows.push(row);
          attemptRows.set(stepId, row);
        }
        break;
      }
      case "model/response": {
        if (record.payload.purpose !== undefined) break;
        const blocks = Array.isArray(record.payload.blocks) ? record.payload.blocks : [];
        const stepId = record.payload.step_id;
        if (typeof stepId === "string") {
          finalSteps.add(stepId);
          finalizeStep(streams, stepId);
          const attempt = attemptRows.get(stepId);
          if (attempt !== undefined) {
            const index = rows.indexOf(attempt);
            if (index >= 0) rows.splice(index, 1);
            attemptRows.delete(stepId);
          }
          const retried = retryAttempts.get(stepId);
          if (retried !== undefined) {
            const row = { kind: "retry" as const, attempt: retried, state: "retried" as const, seq: record.seq };
            rows.push(row);
            retryAttempts.delete(stepId);
          }
        }
        const slot = typeof stepId === "string" ? provisional.get(stepId) : undefined;
        const reasoning = reasoningOfBlocks(blocks);
        if (slot?.reasoning !== undefined) {
          slot.reasoning.running = false;
          slot.reasoning.seq = record.seq;
          if (reasoning !== "") slot.reasoning.text = reasoning;
        } else if (reasoning !== "") {
          rows.push({ kind: "reasoning", text: reasoning, running: false, seq: record.seq });
        }
        const text = textOfBlocks(blocks) || textOf(record);
        if (slot?.message !== undefined) {
          if (text === "") {
            const index = rows.indexOf(slot.message);
            if (index >= 0) rows.splice(index, 1);
          } else {
            slot.message.text = text;
            slot.message.seq = record.seq;
            slot.message.interrupted = record.payload.interrupted === true;
            delete slot.message.streaming;
          }
        } else if (text !== "") {
          rows.push({
            kind: "message",
            role: "assistant",
            text,
            seq: record.seq,
            interrupted: record.payload.interrupted === true,
          });
        }
        if (typeof stepId === "string") provisional.delete(stepId);
        break;
      }
      case "tool/call": {
        openToolCalls += 1;
        const name = record.payload.name;
        const args =
          typeof record.payload.arguments === "object" && record.payload.arguments !== null
            ? (record.payload.arguments as Record<string, unknown>)
            : {};
        if (name === "write" || name === "edit") {
          const path = args.file_path ?? args.path;
          if (typeof path === "string") edited.add(path);
        } else if (name === "read") {
          reads += 1;
        } else if (name === "bash") {
          commands += 1;
        }
        const card = buildToolCard(record);
        const callId = record.payload.tool_call_id;
        if (card !== null && typeof callId === "string" && !toolRows.has(callId)) {
          const row = { kind: "tool" as const, card, seq: record.seq };
          rows.push(row);
          toolRows.set(callId, row);
        }
        break;
      }
      case "tool/result":
      case "tool/cancelled":
      case "approval/response": {
        const callId = record.payload.tool_call_id;
        if (typeof callId !== "string") break;
        const row = toolRows.get(callId);
        if (row !== undefined) applyToolResult(row.card, record);
        break;
      }
      case "turn/end":
        lastEndTs = record.ts;
        openStartTs = null;
        closedSteps +=
          typeof record.payload.steps === "number" ? record.payload.steps : openSteps;
        closedToolCalls +=
          typeof record.payload.tool_calls === "number"
            ? record.payload.tool_calls
            : openToolCalls;
        openSteps = 0;
        openToolCalls = 0;
        break;
      case "model/request":
        openSteps += 1;
        break;
      case "compaction/summary": {
        const view = compactions.get(record.seq);
        if (view !== undefined) rows.push({ kind: "compaction", ...view });
        break;
      }
      case "error/context": {
        const detail =
          typeof record.payload.detail === "string" ? record.payload.detail : "";
        const code =
          typeof record.payload.code === "string"
            ? record.payload.code
            : "CONTEXT_WINDOW_EXCEEDED";
        rows.push({ kind: "context-error", seq: record.seq, code, detail });
        break;
      }
      default:
        if (record.type.startsWith("error/")) {
          // 围栏是画布内的教学卡，不是全局 error-row。
          if (record.type === "error/fence") break;
          const code =
            typeof record.payload.code === "string" ? record.payload.code : record.type;
          const detail = typeof record.payload.detail === "string" ? record.payload.detail : "";
          rows.push({ kind: "error", code, text: detail, seq: record.seq });
        }
        break;
    }
  }
  if (turn === 0) return rows;

  const running = openStartTs !== null;
  const parsedStart = firstStartTs === null ? Number.NaN : Date.parse(firstStartTs);
  const parsedEnd = running || lastEndTs === null ? Number.NaN : Date.parse(lastEndTs);
  const summary: TranscriptRow = {
    kind: "task-summary",
    durationS:
      Number.isFinite(parsedStart) && Number.isFinite(parsedEnd)
        ? Math.max(0, Math.round((parsedEnd - parsedStart) / 1000))
        : null,
    steps: closedSteps + openSteps,
    toolCalls: closedToolCalls + openToolCalls,
    stats: { editedFiles: edited.size, readFiles: reads, commands },
    seq: records.length === 0 ? 0 : records[records.length - 1].seq,
    running,
    startedAt: openStartTs,
  };
  const body = rows.filter(
    (row, index) =>
      !fold || !isProcessRow(row) || (running && index >= openStartIndex),
  );
  return [summary, ...body];
}
