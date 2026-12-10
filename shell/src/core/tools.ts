import type { EventRecord } from "./events";

export type ToolIntent = "terminal" | "read" | "diff" | "search" | "generic";
export type ToolStatus = "running" | "ok" | "failed" | "cancelled";

export interface ToolCard {
  callId: string;
  name: string;
  intent: ToolIntent;
  status: ToolStatus;
  summary: string;
  detail: string | null;
  stat: string | null;
  args: Record<string, unknown>;
  resultText: string | null;
  outcome: string | null;
  approval: string | null;
  cancelled: boolean;
  stepId: string;
  callSeq: number;
  resultSeq: number | null;
}

function asArgs(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
}

function text(value: unknown): string | null {
  return typeof value === "string" && value.trim() !== "" ? value : null;
}

function firstLine(value: unknown): string | null {
  const raw = text(value);
  if (raw === null) return null;
  const line = raw.split("\n").find((item) => item.trim() !== "");
  return line === undefined ? null : line.trim();
}

function lineCount(value: unknown): number {
  const raw = typeof value === "string" ? value : "";
  if (raw === "") return 0;
  return raw.split("\n").length;
}

export function intentOf(name: string): ToolIntent {
  if (name === "bash") return "terminal";
  if (name === "read") return "read";
  if (name === "write" || name === "edit") return "diff";
  if (name === "grep" || name === "glob" || name === "memory") return "search";
  return "generic";
}

function pathOf(args: Record<string, unknown>): string | null {
  return text(args.file_path) ?? text(args.path);
}

function describe(name: string, args: Record<string, unknown>): {
  summary: string;
  detail: string | null;
  stat: string | null;
} {
  if (name === "bash") {
    return {
      summary: "命令已执行",
      detail: firstLine(args.command),
      stat: null,
    };
  }
  if (name === "read") {
    return { summary: "已读取", detail: pathOf(args), stat: null };
  }
  if (name === "write" || name === "edit") {
    const added = name === "edit" ? lineCount(args.new_string) : null;
    const removed = name === "edit" ? lineCount(args.old_string) : null;
    return {
      summary: "已编辑 1 个文件",
      detail: pathOf(args),
      stat: added === null || removed === null ? null : `+${added} −${removed}`,
    };
  }
  if (name === "grep" || name === "glob") {
    return {
      summary: "已搜索",
      detail: text(args.pattern) ?? pathOf(args),
      stat: null,
    };
  }
  if (name === "memory") {
    return {
      summary: "记忆操作完成",
      detail: text(args.action) ?? text(args.topic) ?? text(args.scope),
      stat: null,
    };
  }
  if (name === "goal") {
    return { summary: "目标操作完成", detail: text(args.action), stat: null };
  }
  if (name === "todo") {
    const items = Array.isArray(args.items) ? args.items.length : null;
    return {
      summary: "待办已更新",
      detail: items === null ? null : `${items} 项`,
      stat: null,
    };
  }
  if (name === "ask_user") {
    return { summary: "已询问", detail: firstLine(args.question), stat: null };
  }
  if (name === "present") {
    return { summary: "已展示", detail: text(args.path), stat: null };
  }
  if (name === "subagent") {
    return { summary: "子代理完成", detail: firstLine(args.task), stat: null };
  }
  return { summary: `${name} 完成`, detail: null, stat: null };
}

export function buildToolCard(record: EventRecord): ToolCard | null {
  if (record.type !== "tool/call") return null;
  const callId = record.payload.tool_call_id;
  const name = record.payload.name;
  if (typeof callId !== "string" || typeof name !== "string") return null;
  const args = asArgs(record.payload.arguments);
  const stepId = typeof record.payload.step_id === "string" ? record.payload.step_id : "";
  const view = describe(name, args);
  return {
    callId,
    name,
    intent: intentOf(name),
    status: "running",
    summary: view.summary,
    detail: view.detail,
    stat: view.stat,
    args,
    resultText: null,
    outcome: null,
    approval: null,
    cancelled: false,
    stepId,
    callSeq: record.seq,
    resultSeq: null,
  };
}

export function applyToolResult(card: ToolCard, record: EventRecord): void {
  if (record.type === "tool/result") {
    const outcome = typeof record.payload.outcome === "string" ? record.payload.outcome : "ERROR";
    const content = typeof record.payload.content === "string" ? record.payload.content : "";
    card.outcome = outcome;
    card.resultText = content;
    card.resultSeq = record.seq;
    card.cancelled = outcome === "TOOL_CANCELLED";
    card.status = card.cancelled ? "cancelled" : outcome === "OK" ? "ok" : "failed";
    if (card.status !== "ok") {
      const failed: Record<string, string> = {
        bash: "命令执行失败",
        read: "读取失败",
        write: "编辑失败 1 个文件",
        edit: "编辑失败 1 个文件",
        grep: "搜索失败",
        glob: "搜索失败",
        memory: "记忆操作失败",
        goal: "目标操作失败",
        todo: "待办更新失败",
        ask_user: "询问失败",
        present: "展示失败",
        subagent: "子代理失败",
      };
      card.summary =
        card.status === "cancelled" ? `${card.name} 已取消` : (failed[card.name] ?? `${card.name} 失败`);
      // 审批超时是 fail-closed 的拒绝，不是「已批准」；文案要能让人看出发生了什么。
      if (outcome === "DENIED_BY_APPROVAL" && card.approval === "UNAVAILABLE") {
        card.summary = "审批已超时，工具被拒";
      }
    }
    return;
  }
  if (record.type === "approval/response") {
    const decision = record.payload.decision;
    if (typeof decision === "string") card.approval = decision;
    return;
  }
  if (record.type === "tool/cancelled") {
    card.cancelled = true;
    card.status = "cancelled";
    card.resultSeq = record.seq;
    card.summary = "已取消";
  }
}

/** 按调用顺序返回当前所有工具卡；迟到的结果只更新已有卡。 */
export function toolCards(records: readonly EventRecord[]): ToolCard[] {
  const order: ToolCard[] = [];
  const byId = new Map<string, ToolCard>();
  for (const record of records) {
    if (record.type === "tool/call") {
      const card = buildToolCard(record);
      if (card !== null && !byId.has(card.callId)) {
        byId.set(card.callId, card);
        order.push(card);
      }
      continue;
    }
    const callId = record.payload.tool_call_id;
    if (typeof callId !== "string") continue;
    const card = byId.get(callId);
    if (card !== undefined) applyToolResult(card, record);
  }
  return order;
}

/** 某一步从 step/start 到 step/end 的时长；未结束返回 null。 */
export function stepTiming(records: readonly EventRecord[], stepId: string): number | null {
  let start: number | null = null;
  for (const record of records) {
    if (record.payload.step_id !== stepId) continue;
    if (record.type === "step/start") start = Date.parse(record.ts);
    else if (record.type === "step/end") {
      const end = Date.parse(record.ts);
      if (start !== null && Number.isFinite(start) && Number.isFinite(end)) {
        return Math.max(0, end - start);
      }
    }
  }
  return null;
}
