import type { EventRecord } from "./events";

/** 五条 `error/fence` 码 + 两条 `tool/result.outcome` 的教学文案（逐字固定）。 */
export const FENCE_TEXT: Record<string, string> = {
  OUTSIDE_WORKSPACE: "只能读写会话工作区内的路径",
  SANDBOX_DENIES_WRITE: "当前只读档位不允许写",
  SANDBOX_UNAVAILABLE: "没有可用的受限执行器",
  APPROVAL_DENIED: "人拒绝了这次操作",
  APPROVAL_UNAVAILABLE: "问不到人，按拒绝处理",
  WRITE_WITHOUT_READ: "先 read 再 write/edit",
  STALE_EDIT: "文件已变，先重新 read",
};

const OUTCOME_CODES = new Set(["WRITE_WITHOUT_READ", "STALE_EDIT"]);

export interface FenceRow {
  seq: number;
  callId: string | null;
  code: string;
  path: string | null;
  detail: string | null;
  text: string;
}

function argPath(args: Record<string, unknown>): string | null {
  const value = args.file_path ?? args.path;
  return typeof value === "string" && value !== "" ? value : null;
}

function textOf(code: string): string {
  return FENCE_TEXT[code] ?? code;
}

/**
 * 围栏教学卡的两个来源：`error/fence` 事件，以及不落 fence 的两条 `tool/result.outcome`。
 * 与同 `tool_call_id` 的工具卡共存，不生成全局 error-row。
 */
export function deriveFences(records: readonly EventRecord[]): FenceRow[] {
  const calls = new Map<string, Record<string, unknown>>();
  for (const record of records) {
    if (record.type !== "tool/call") continue;
    const callId = record.payload.tool_call_id;
    if (typeof callId !== "string") continue;
    const args = record.payload.arguments;
    calls.set(
      callId,
      typeof args === "object" && args !== null ? (args as Record<string, unknown>) : {},
    );
  }

  const rows: FenceRow[] = [];
  for (const record of records) {
    if (record.type === "error/fence") {
      const code = typeof record.payload.code === "string" ? record.payload.code : "";
      if (code === "") continue;
      const path =
        typeof record.payload.path === "string" && record.payload.path !== ""
          ? record.payload.path
          : typeof record.payload.raw_path === "string" && record.payload.raw_path !== ""
            ? record.payload.raw_path
            : null;
      rows.push({
        seq: record.seq,
        callId:
          typeof record.payload.tool_call_id === "string" ? record.payload.tool_call_id : null,
        code,
        path,
        detail: typeof record.payload.detail === "string" ? record.payload.detail : null,
        text: textOf(code),
      });
      continue;
    }
    if (record.type !== "tool/result") continue;
    const outcome = record.payload.outcome;
    if (typeof outcome !== "string" || !OUTCOME_CODES.has(outcome)) continue;
    const callId = typeof record.payload.tool_call_id === "string" ? record.payload.tool_call_id : null;
    const args = callId === null ? undefined : calls.get(callId);
    rows.push({
      seq: record.seq,
      callId,
      code: outcome,
      path: args === undefined ? null : argPath(args),
      detail: typeof record.payload.content === "string" ? record.payload.content : null,
      text: textOf(outcome),
    });
  }
  return rows;
}
