import type { EventRecord } from "./events";
import { derivePhase, type PhaseView } from "./phases";

export type SessionTone = "pending" | "running" | "idle" | "ended";

export interface SessionBadge {
  tone: SessionTone;
  label: string;
  detail: string | null;
}

export interface SessionHeaderView {
  title: string;
  shortId: string;
  workspace: string | null;
  model: string | null;
  approval: string | null;
  sandbox: string | null;
  badge: SessionBadge;
}

export interface SessionEntryLike {
  session_id: string;
  title: string;
  status: string;
  workspace: string;
}

const ID_LENGTH = 8;

function text(value: unknown): string | null {
  return typeof value === "string" && value !== "" ? value : null;
}

/**
 * 侧栏与会话头共用的状态分类。
 * ended 最高；待决审批/问答压过运行中；其余按宿主 status。
 */
export function sessionBadge(status: string, phase: PhaseView | null): SessionBadge {
  if (status === "ended") return { tone: "ended", label: "已结束", detail: null };
  if (phase?.phase === "approval") {
    return { tone: "pending", label: "等待审批", detail: phase.detail };
  }
  if (phase?.phase === "question") {
    return { tone: "pending", label: "等待回答", detail: phase.detail };
  }
  if (status === "running") return { tone: "running", label: "运行中", detail: null };
  return { tone: "idle", label: "空闲", detail: null };
}

/** 会话头只读 durable 记录与会话条目，不发请求。 */
export function deriveSessionHeader(
  records: readonly EventRecord[],
  session: SessionEntryLike | null,
  decidedApprovals?: ReadonlySet<string>,
): SessionHeaderView {
  const start = records.find((item) => item.type === "session/start") ?? null;
  const payload = start?.payload ?? {};
  const id = session?.session_id ?? start?.session_id ?? "";
  const provider = text(payload.provider);
  const model = text(payload.model);
  const workspace = text(payload.workspace) ?? text(session?.workspace);
  const title = text(session?.title) ?? (id === "" ? "会话" : id.slice(0, ID_LENGTH));
  const status = session?.status ?? "idle";
  return {
    title,
    shortId: id.slice(0, ID_LENGTH),
    workspace,
    model: provider !== null && model !== null ? `${provider}/${model}` : null,
    approval: text(payload.approval),
    sandbox: text(payload.sandbox),
    badge: sessionBadge(status, derivePhase(records, decidedApprovals)),
  };
}
