import type { EventRecord } from "./events";
import { pendingInteractions } from "./pending";

/** 未闭合的待决交互（审批/问答），key 带类型前缀避免审批与问答 id 撞车。 */
export interface AttentionItem {
  key: string;
  kind: "approval" | "question";
  detail: string;
}

export interface AttentionSnapshot {
  pending: AttentionItem[];
  lastTurnEndSeq: number | null;
  lastStopReason: string | null;
}

export interface AttentionContext {
  sessionId: string;
  title: string;
}

export type AttentionKind = "approval" | "question" | "turn-end";

export interface AttentionEvent {
  kind: AttentionKind;
  /** 差量去重键：`approval:<id>` / `question:<id>` / `turn-end:<seq>`。 */
  key: string;
  /** 通知替换键：同会话同类事件共用一个 tag。 */
  tag: string;
  sessionId: string;
  title: string;
  body: string;
}

const STOP_REASON_TEXT: Record<string, string> = {
  MODEL_COMPLETED: "本轮已完成",
  MAX_STEPS: "本轮已停止：达到步数上限",
  PROVIDER_ERROR: "本轮已停止：模型请求失败",
  NETWORK_ERROR: "本轮已停止：无法联网",
  ABORTED: "本轮已停止：已取消",
  FENCE_DENIED: "本轮已停止：被围栏拒绝",
  CONTEXT_WINDOW_EXCEEDED: "本轮已停止：上下文超出窗口",
  TEAM_BUDGET_EXCEEDED: "本轮已停止：团队预算超限",
};

function firstLine(text: string): string {
  return text.split("\n")[0].trim();
}

/** 审批 detail：计划复核优先于工具名（`exit_plan_mode` 落的就是 plan-review 审批）。 */
function approvalPurpose(records: readonly EventRecord[]): Map<string, string> {
  const purposes = new Map<string, string>();
  for (const record of records) {
    if (record.type !== "approval/request") continue;
    const id = record.payload.tool_call_id;
    const purpose = record.payload.purpose;
    if (typeof id === "string" && typeof purpose === "string") purposes.set(id, purpose);
  }
  return purposes;
}

export function attentionSnapshot(records: readonly EventRecord[]): AttentionSnapshot {
  const purposes = approvalPurpose(records);
  const pending = pendingInteractions(records).map((item): AttentionItem => {
    if (item.kind === "approval") {
      return {
        key: `approval:${item.id}`,
        kind: "approval",
        detail: purposes.get(item.id) === "plan-review" ? "计划复核" : item.name,
      };
    }
    return { key: `question:${item.id}`, kind: "question", detail: firstLine(item.question) };
  });

  let lastTurnEndSeq: number | null = null;
  let lastStopReason: string | null = null;
  for (const record of records) {
    if (record.type !== "turn/end") continue;
    lastTurnEndSeq = record.seq;
    const reason = record.payload.stop_reason;
    lastStopReason = typeof reason === "string" ? reason : null;
  }
  return { pending, lastTurnEndSeq, lastStopReason };
}

function titleOf(ctx: AttentionContext): string {
  return ctx.title.trim() === "" ? ctx.sessionId.slice(0, 8) : ctx.title;
}

function bodyOf(item: AttentionItem): string {
  return item.kind === "approval" ? `需要审批：${item.detail}` : `需要回答：${item.detail}`;
}

export function attentionEvents(
  prev: AttentionSnapshot,
  next: AttentionSnapshot,
  ctx: AttentionContext,
): AttentionEvent[] {
  const seen = new Set(prev.pending.map((item) => item.key));
  const events: AttentionEvent[] = [];
  for (const item of next.pending) {
    if (seen.has(item.key)) continue;
    events.push({
      kind: item.kind,
      key: item.key,
      tag: `${ctx.sessionId}:${item.kind}`,
      sessionId: ctx.sessionId,
      title: titleOf(ctx),
      body: bodyOf(item),
    });
  }
  if (next.lastTurnEndSeq !== null && next.lastTurnEndSeq !== prev.lastTurnEndSeq) {
    events.push({
      kind: "turn-end",
      key: `turn-end:${next.lastTurnEndSeq}`,
      tag: `${ctx.sessionId}:turn-end`,
      sessionId: ctx.sessionId,
      title: titleOf(ctx),
      body: STOP_REASON_TEXT[next.lastStopReason ?? ""] ?? "本轮已停止",
    });
  }
  return events;
}
