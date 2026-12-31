import type { EventRecord } from "./events";
import { compactionSummaries } from "./compaction";
import { categoryOf, type Category, type StepGroupRow, type TurnGroupRow } from "./groups";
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

/** 画布行：轮级父行（轮尾）、步骤级父行、消息、过程子行与围栏/压缩/目标/工件。 */
export type TranscriptRow =
  | TurnGroupRow
  | StepGroupRow
  | {
      kind: "message";
      role: "user" | "assistant";
      text: string;
      seq: number | null;
      interrupted: boolean;
      /** 落盘时间：用户气泡下方的时间行用；快照基线没有时间。 */
      ts?: string | null;
      /** 只出现在未定稿的流式行上；定稿后移除该字段。 */
      streaming?: boolean;
    }
  | { kind: "reasoning"; text: string; running: boolean; seq: number }
  | { kind: "tool"; card: ToolCard; seq: number }
  | { kind: "goal-round"; round: number; cap: number | null; seq: number }
  | { kind: "artifact"; path: string; title: string; seq: number }
  | { kind: "attempt"; text: string; seq: number }
  | { kind: "retry"; attempt: number; state: "retried"; seq: number }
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
  | { kind: "context-error"; seq: number; code: string; detail: string }
  | { kind: "schedule-result"; planId: string; rejected: boolean; seq: number };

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
    rows.push({ kind: "message", role, text: content, seq: null, interrupted: false, ts: null });
  }
  return rows;
}

/** 画布的唯一取数口径：回放未追平基线时显示基线，追平后只显示 reducer 投影。 */
export function visibleCanvas(
  projection: ProjectionState,
  baseline: Baseline | null,
): CanvasView {
  if (baseline !== null && projection.lastSeq < baseline.lastSeq) {
    return { source: "snapshot", rows: baseline.rows, foldedTurns: 0 };
  }
  return {
    source: "projection",
    rows: transcript(projection.records),
    foldedTurns: projection.foldedTurns,
  };
}

/** 在跑表里最后一个（最近发起的）工具分类；空表为 null。 */
function lastLiveCategory(live: ReadonlyMap<string, Category>): Category | null {
  let last: Category | null = null;
  for (const category of live.values()) last = category;
  return last;
}

/**
 * durable 记录 → 画布行。只做展示投影，不移动游标、不写日志。
 *
 * 过程以**轮**为边界：`turn/start` 推入一个轮级父行（轮尾），该轮的思考行、工具行、
 * 被打断尝试行与静态「已重试」行是它的子行；用户消息与助手回答不归父行、不随折叠消失。
 * 等待与重试不建画布行——它们是相位输入（`derivePhase`）。
 */
export function transcript(records: readonly EventRecord[]): TranscriptRow[] {
  const rows: TranscriptRow[] = [];
  let turn = 0;
  let open: TurnGroupRow | null = null;
  const liveCalls = new Map<string, Category>();
  const streams: StreamTable = new Map();
  const finalSteps = new Set<string>();
  const provisional = new Map<string, ProvisionalRows>();
  const attemptRows = new Map<string, Extract<TranscriptRow, { kind: "attempt" }>>();
  const retryAttempts = new Map<string, number>();
  const toolRows = new Map<string, Extract<TranscriptRow, { kind: "tool" }>>();
  const goalCaps = new Map<number, number>();
  let latestGoalCap: number | null = null;
  /** 轮内步骤序号与 `step_id → 步骤行`：动作行按 `step_id` 归到对应步骤。 */
  let stepInTurn = 0;
  const stepRows = new Map<string, StepGroupRow>();
  const compactions = new Map(
    compactionSummaries(records).map((view) => [view.seq, view]),
  );

  for (const record of records) {
    switch (record.type) {
      case "turn/start": {
        turn += 1;
        liveCalls.clear();
        stepInTurn = 0;
        stepRows.clear();
        const row: TurnGroupRow = {
          kind: "turn-group",
          turn,
          seq: record.seq,
          running: true,
          startedAt: record.ts,
          endedAt: null,
          steps: 0,
          toolCalls: 0,
          counts: {},
          stats: { editedPaths: [], readFiles: 0, commands: 0 },
          liveCategory: null,
          blocked: false,
          stopReason: null,
        };
        rows.push(row);
        open = row;
        break;
      }
      case "step/start": {
        if (open === null) break;
        stepInTurn += 1;
        const row: StepGroupRow = {
          kind: "step-group",
          step: stepInTurn,
          turn: open.turn,
          seq: record.seq,
          running: true,
          toolCalls: 0,
          hasText: false,
        };
        rows.push(row);
        const stepId = record.payload.step_id;
        if (typeof stepId === "string") stepRows.set(stepId, row);
        break;
      }
      case "step/end": {
        const stepId = record.payload.step_id;
        if (typeof stepId !== "string") break;
        const row = stepRows.get(stepId);
        if (row !== undefined) row.running = false;
        break;
      }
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
              ts: record.ts,
              streaming: true,
            };
            rows.push(slot.message);
          } else {
            slot.message.text = text;
          }
          const stepRow = stepRows.get(stepId);
          if (stepRow !== undefined) stepRow.hasText = true;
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
          ts: record.ts,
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
        if (typeof stepId === "string" && text !== "") {
          const stepRow = stepRows.get(stepId);
          if (stepRow !== undefined) stepRow.hasText = true;
        }
        if (slot?.message !== undefined) {
          if (text === "") {
            const index = rows.indexOf(slot.message);
            if (index >= 0) rows.splice(index, 1);
          } else {
            slot.message.text = text;
            slot.message.seq = record.seq;
            slot.message.ts = record.ts;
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
            ts: record.ts,
          });
        }
        if (typeof stepId === "string") provisional.delete(stepId);
        break;
      }
      case "tool/call": {
        const name = record.payload.name;
        const category = typeof name === "string" ? categoryOf(name) : "tools";
        const args =
          typeof record.payload.arguments === "object" && record.payload.arguments !== null
            ? (record.payload.arguments as Record<string, unknown>)
            : {};
        if (open !== null) {
          open.toolCalls += 1;
          open.counts[category] = (open.counts[category] ?? 0) + 1;
          if (name === "write" || name === "edit") {
            const path = args.file_path ?? args.path;
            if (typeof path === "string" && !open.stats.editedPaths.includes(path)) {
              open.stats.editedPaths.push(path);
            }
          } else if (name === "read") {
            open.stats.readFiles += 1;
          } else if (name === "bash") {
            open.stats.commands += 1;
          }
        }
        const callId = record.payload.tool_call_id;
        if (typeof callId === "string") {
          liveCalls.set(callId, category);
          if (open !== null) open.liveCategory = lastLiveCategory(liveCalls);
        }
        const callStep = record.payload.step_id;
        if (typeof callStep === "string") {
          const stepRow = stepRows.get(callStep);
          if (stepRow !== undefined) stepRow.toolCalls += 1;
        }
        const card = buildToolCard(record);
        if (card !== null && typeof callId === "string" && !toolRows.has(callId)) {
          const row = { kind: "tool" as const, card, seq: record.seq };
          rows.push(row);
          toolRows.set(callId, row);
        }
        break;
      }
      case "tool/result":
      case "tool/cancelled": {
        const callId = record.payload.tool_call_id;
        if (typeof callId !== "string") break;
        liveCalls.delete(callId);
        if (open !== null) open.liveCategory = lastLiveCategory(liveCalls);
        const row = toolRows.get(callId);
        if (row !== undefined) applyToolResult(row.card, record);
        const resultText = row?.card.resultText ?? "";
        if (
          open !== null &&
          row?.card.status === "failed" &&
          /sandbox|boundary|denied|工作区|边界|沙箱|权限/i.test(resultText)
        ) {
          open.blocked = true;
        }
        break;
      }
      case "approval/response": {
        const callId = record.payload.tool_call_id;
        if (typeof callId !== "string") break;
        const row = toolRows.get(callId);
        if (row !== undefined) applyToolResult(row.card, record);
        break;
      }
      case "turn/end": {
        if (open !== null) {
          open.running = false;
          open.endedAt = record.ts;
          open.liveCategory = null;
          if (typeof record.payload.steps === "number") open.steps = record.payload.steps;
          if (typeof record.payload.tool_calls === "number") {
            open.toolCalls = record.payload.tool_calls;
          }
          if (typeof record.payload.stop_reason === "string") {
            open.stopReason = record.payload.stop_reason;
          }
          open = null;
        }
        for (const stepRow of stepRows.values()) stepRow.running = false;
        liveCalls.clear();
        break;
      }
      case "model/request": {
        if (open !== null) open.steps += 1;
        break;
      }
      case "question/answered": {
        // 确认卡决策落盘后，同一张卡片转为结果态（行内显示实际写入与单行撤销）。
        if (record.payload.kind !== "schedule-plan") break;
        const planId = record.payload.plan_id ?? record.payload.question_id;
        if (typeof planId !== "string") break;
        rows.push({
          kind: "schedule-result",
          planId,
          rejected: record.payload.reject_all === true,
          seq: record.seq,
        });
        break;
      }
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
  return rows;
}
