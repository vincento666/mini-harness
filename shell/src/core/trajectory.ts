import type { EventRecord } from "./events";
import { textOfBlocks } from "./stream";

export type TrajectoryRole = "SYSTEM" | "CONTEXT" | "USER" | "ASSISTANT" | "TOOL";

export interface TrajectoryRow {
  seq: number;
  type: string;
  role: TrajectoryRole;
  text: string;
  toolCallId: string | null;
  /** 工具参数 JSON；非工具行为 null。 */
  args: string | null;
  /** 配对 `tool/result` 的首行摘要；未配对为 null。 */
  result: string | null;
}

export interface TrajectoryStep {
  stepId: string;
  seq: number;
  rows: TrajectoryRow[];
}

export interface TrajectoryTurn {
  turn: number;
  seq: number;
  durationS: number | null;
  /** 轮内不属于任何 Step 的行（用户/注入消息）。 */
  rows: TrajectoryRow[];
  steps: TrajectoryStep[];
  toolCalls: number;
}

export interface TrajectoryChips {
  durationS: number | null;
  turns: number;
  steps: number;
  toolCalls: number;
}

export interface TrajectoryData {
  /** 首个 `turn/start` 之前的行（`session/start` 等）。 */
  preamble: TrajectoryRow[];
  turns: TrajectoryTurn[];
  chips: TrajectoryChips;
}

const INJECTED_SOURCES = new Set(["workspace-instructions", "skill-catalog"]);

function textOf(record: EventRecord): string {
  const blocks = record.payload.blocks;
  if (Array.isArray(blocks)) {
    const text = textOfBlocks(blocks);
    if (text !== "") return text;
  }
  const content = record.payload.content;
  return typeof content === "string" ? content : "";
}

function roleOf(record: EventRecord): TrajectoryRole | null {
  switch (record.type) {
    case "session/start":
      return "SYSTEM";
    case "memory/loaded":
      return "CONTEXT";
    case "user/message": {
      const source = record.payload.source;
      return typeof source === "string" && INJECTED_SOURCES.has(source) ? "CONTEXT" : "USER";
    }
    case "model/response":
      return "ASSISTANT";
    case "tool/call":
    case "tool/result":
    case "tool/cancelled":
      return "TOOL";
    default:
      return null;
  }
}

function firstLine(value: unknown, limit = 200): string | null {
  if (typeof value !== "string" || value.trim() === "") return null;
  const line = value.split("\n").find((item) => item.trim() !== "");
  if (line === undefined) return null;
  const trimmed = line.trim();
  return trimmed.length > limit ? `${trimmed.slice(0, limit)}…` : trimmed;
}

function argsJson(value: unknown): string | null {
  if (typeof value !== "object" || value === null) return null;
  try {
    return JSON.stringify(value);
  } catch {
    return null;
  }
}

function isCompaction(record: EventRecord): boolean {
  return record.payload.purpose === "compaction";
}

/** durable 记录 → Turn/Step 树；只做展示投影，未知类型跳过。 */
export function trajectory(records: readonly EventRecord[]): TrajectoryData {
  const preamble: TrajectoryRow[] = [];
  const turns: TrajectoryTurn[] = [];
  const toolRows = new Map<string, TrajectoryRow>();
  let currentTurn: TrajectoryTurn | null = null;
  let currentStep: TrajectoryStep | null = null;
  let turnStartTs: number | null = null;
  let steps = 0;
  let toolCalls = 0;
  let firstTs: number | null = null;
  let lastTs: number | null = null;

  const ts = (record: EventRecord): number => Date.parse(record.ts);

  for (const record of records) {
    const parsed = ts(record);
    if (Number.isFinite(parsed)) {
      if (firstTs === null) firstTs = parsed;
      lastTs = parsed;
    }
    if (record.type === "turn/start") {
      currentTurn = { turn: turns.length + 1, seq: record.seq, durationS: null, rows: [], steps: [], toolCalls: 0 };
      turns.push(currentTurn);
      currentStep = null;
      turnStartTs = ts(record);
      continue;
    }
    if (record.type === "turn/end") {
      if (currentTurn !== null && turnStartTs !== null) {
        const end = ts(record);
        if (Number.isFinite(turnStartTs) && Number.isFinite(end)) {
          currentTurn.durationS = Math.max(0, Math.round((end - turnStartTs) / 1000));
        }
      }
      currentTurn = null;
      currentStep = null;
      continue;
    }
    if (record.type === "model/request") {
      if (isCompaction(record)) continue;
      steps += 1;
      const stepId = record.payload.step_id;
      if (currentTurn !== null && typeof stepId === "string") {
        currentStep = { stepId, seq: record.seq, rows: [] };
        currentTurn.steps.push(currentStep);
      }
      continue;
    }
    if (record.type === "assistant/chunk") continue;

    const role = roleOf(record);
    if (role === null) continue;
    if (record.type === "model/response" && isCompaction(record)) continue;

    if (record.type === "tool/result" || record.type === "tool/cancelled") {
      const callId = record.payload.tool_call_id;
      if (typeof callId === "string") {
        const row = toolRows.get(callId);
        if (row !== undefined) row.result = firstLine(record.payload.content);
      }
      continue;
    }

    const row: TrajectoryRow = {
      seq: record.seq,
      type: record.type,
      role,
      text: textOf(record),
      toolCallId: null,
      args: null,
      result: null,
    };
    if (record.type === "tool/call") {
      toolCalls += 1;
      const callId = record.payload.tool_call_id;
      if (typeof callId === "string") row.toolCallId = callId;
      row.args = argsJson(record.payload.arguments);
      row.text = typeof record.payload.name === "string" ? record.payload.name : "tool";
      if (currentTurn !== null) currentTurn.toolCalls += 1;
    }

    if (record.type === "tool/call" && typeof row.toolCallId === "string") {
      toolRows.set(row.toolCallId, row);
    }

    if (currentTurn === null) {
      preamble.push(row);
    } else if (currentStep !== null && typeof record.payload.step_id === "string") {
      currentStep.rows.push(row);
    } else {
      currentTurn.rows.push(row);
    }
  }

  const durationS =
    firstTs === null || lastTs === null ? null : Math.max(0, Math.round((lastTs - firstTs) / 1000));
  return {
    preamble,
    turns,
    chips: { durationS, turns: turns.length, steps, toolCalls },
  };
}
