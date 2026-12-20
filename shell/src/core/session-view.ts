import type { EventRecord } from "./events";
import { currentPermission } from "./permission";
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

function whole(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) ? value : null;
}

/** 当前模型选择：端点三条 + 窗口两条；`fixture` 只在 mock 下有值。 */
export interface ModelSelection {
  provider: string;
  model: string | null;
  base_url: string | null;
  api_key_env: string | null;
  window: number | null;
  reserve: number | null;
  fixture: string | null;
  /** 该轮实际生效的思考强度；旧日志没有这个键时是 null（按未知处理，不猜）。 */
  reasoning_effort: string | null;
}

/**
 * 当前选择 = 最后一条带 `provider` 的 `model/request`；没有这样的记录时回落
 * `session/start.payload`（旧日志与「还没发过请求」两档）。两者都没有时 `null`。
 *
 * 与 resume 共享同一条派生规则（design §4），但它只读记录、不发请求。
 */
export function currentSelection(records: readonly EventRecord[]): ModelSelection | null {
  for (let index = records.length - 1; index >= 0; index -= 1) {
    const record = records[index];
    if (record.type !== "model/request") continue;
    const provider = text(record.payload.provider);
    if (provider === null) continue;
    return {
      provider,
      model: text(record.payload.model),
      base_url: text(record.payload.base_url),
      api_key_env: text(record.payload.api_key_env),
      window: whole(record.payload.window),
      reserve: whole(record.payload.reserve),
      fixture: text(record.payload.fixture),
      reasoning_effort: text(record.payload.reasoning_effort),
    };
  }
  const start = records.find((item) => item.type === "session/start") ?? null;
  const payload = start?.payload ?? {};
  const provider = text(payload.provider);
  if (provider === null) return null;
  return {
    provider,
    model: text(payload.model),
    base_url: text(payload.base_url),
    api_key_env: text(payload.api_key_env),
    window: whole(payload.window),
    reserve: whole(payload.reserve),
    fixture: null,
    reasoning_effort: text(payload.reasoning_effort),
  };
}

/** 模型徽标的显示文本：有 model 是 `provider/model`，mock 只显示 provider。 */
export function selectionLabel(selection: ModelSelection | null): string | null {
  if (selection === null) return null;
  return selection.model === null
    ? selection.provider
    : `${selection.provider}/${selection.model}`;
}

/**
 * 侧栏与会话头共用的状态分类。
 * ended 最高；待决审批/问答压过运行中；其余按宿主 status。
 * `ended` 是宿主事实，但产品上始终可继续，所以文案不写终态措辞。
 */
export function sessionBadge(status: string, phase: PhaseView | null): SessionBadge {
  if (status === "ended") return { tone: "ended", label: "可继续", detail: null };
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
  const workspace = text(payload.workspace) ?? text(session?.workspace);
  const title = text(session?.title) ?? (id === "" ? "会话" : id.slice(0, ID_LENGTH));
  const status = session?.status ?? "idle";
  // 权限以最后一条带 approval 的 turn/start 为准，不读创建快照（ADR-0067）。
  const permission = currentPermission(records);
  return {
    title,
    shortId: id.slice(0, ID_LENGTH),
    workspace,
    model: selectionLabel(currentSelection(records)),
    approval: permission?.approval ?? null,
    sandbox: permission?.sandbox ?? null,
    badge: sessionBadge(status, derivePhase(records, decidedApprovals)),
  };
}
