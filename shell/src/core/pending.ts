import type { EventRecord } from "./events";

/** 乐观气泡：发送成功后先显示，durable `user/message` 到达即收口。 */
export interface PendingMessage {
  id: number;
  content: string;
  queued: boolean;
  baselineSeq: number;
}

function contentOf(record: EventRecord): string {
  const content = record.payload.content;
  return typeof content === "string" ? content : "";
}

/** 同内容且 seq 在发送基线之后的 durable `user/message` 视为这条乐观消息的落盘版本。 */
export function reconcilePending(
  pending: readonly PendingMessage[],
  records: readonly EventRecord[],
): PendingMessage[] {
  return pending.filter(
    (message) =>
      !records.some(
        (record) =>
          record.seq > message.baselineSeq &&
          record.type === "user/message" &&
          contentOf(record) === message.content,
      ),
  );
}

export interface PendingApproval {
  kind: "approval";
  id: string;
  stepId: string;
  name: string;
  args: Record<string, unknown>;
  /** 工具在提问前现算的审批简报（A-7：状态 / schema / 上下文 / 改动理由）；没有就是 null。 */
  brief: string | null;
  seq: number;
}

export interface PendingQuestion {
  kind: "question";
  id: string;
  question: string;
  options: string[];
  seq: number;
}

export type PendingInteraction = PendingApproval | PendingQuestion;

function argsOf(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
}

/** 未定稿的审批/问答，按 seq 升序；同一时刻只应展示队首。 */
export function pendingInteractions(records: readonly EventRecord[]): PendingInteraction[] {
  const approvals = new Map<string, PendingApproval>();
  const questions = new Map<string, PendingQuestion>();

  for (const record of records) {
    switch (record.type) {
      case "approval/request": {
        const id = record.payload.tool_call_id;
        if (typeof id !== "string") break;
        approvals.set(id, {
          kind: "approval",
          id,
          stepId: typeof record.payload.step_id === "string" ? record.payload.step_id : "",
          name: typeof record.payload.name === "string" ? record.payload.name : "工具",
          args: argsOf(record.payload.arguments),
          brief: typeof record.payload.brief === "string" ? record.payload.brief : null,
          seq: record.seq,
        });
        break;
      }
      case "approval/response": {
        const id = record.payload.tool_call_id;
        if (typeof id === "string") approvals.delete(id);
        break;
      }
      case "question/asked": {
        const id = record.payload.question_id;
        if (typeof id !== "string") break;
        questions.set(id, {
          kind: "question",
          id,
          question: typeof record.payload.question === "string" ? record.payload.question : "",
          options: Array.isArray(record.payload.options)
            ? record.payload.options.filter((item): item is string => typeof item === "string")
            : [],
          seq: record.seq,
        });
        break;
      }
      case "question/answered": {
        const id = record.payload.question_id;
        if (typeof id === "string") questions.delete(id);
        break;
      }
      case "tool/result": {
        if (record.payload.outcome !== "QUESTION_UNAVAILABLE") break;
        const id = record.payload.tool_call_id;
        if (typeof id === "string") questions.delete(id);
        break;
      }
      default:
        break;
    }
  }

  return [...approvals.values(), ...questions.values()].sort((a, b) => a.seq - b.seq);
}

/** 剩余秒数；`timeoutSeconds === 0` 表示无限等待（null）。 */
export function remainingSeconds(
  timeoutSeconds: number,
  receivedAtMs: number,
  nowMs: number,
): number | null {
  if (timeoutSeconds <= 0) return null;
  return Math.max(0, Math.ceil((receivedAtMs + timeoutSeconds * 1000 - nowMs) / 1000));
}
