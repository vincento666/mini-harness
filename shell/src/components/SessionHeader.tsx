import type { EventRecord } from "../core/events";
import {
  deriveSessionHeader,
  type SessionEntryLike,
  type SessionTone,
} from "../core/session-view";

const APPROVAL_LABEL: Record<string, string> = {
  ask: "询问",
  auto: "自动",
};

const SANDBOX_LABEL: Record<string, string> = {
  "read-only": "只读",
  "workspace-write": "工作区可写",
  "danger-full-access": "完全访问",
};

const TONE_CLASS: Record<SessionTone, string> = {
  pending: "pending",
  running: "running",
  idle: "idle",
  ended: "ended",
};

interface Props {
  session: SessionEntryLike | null;
  records: readonly EventRecord[];
  decidedApprovals?: ReadonlySet<string>;
  /** 团队/成员 pill 占位；团队会话字段接入宿主前默认不显示。 */
  team?: boolean;
  member?: boolean;
}

function value(input: string | null): string {
  return input ?? "—";
}

export default function SessionHeader({ session, records, decidedApprovals, team = false, member = false }: Props) {
  const view = deriveSessionHeader(records, session, decidedApprovals);
  return (
    <div data-testid="session-header" className="session-head">
      <div data-testid="canvas-current" title={view.title} className="session-title">
        {view.title}
      </div>
      {team ? <span data-testid="session-team-pill" className="team-pill">智能体团队 · Lead</span> : null}
      {member ? <span data-testid="session-member-pill" className="team-pill member">成员会话</span> : null}
      <div className="sr-only">
      <div data-testid="session-header-meta" className="session-meta">
        <span title={view.workspace ?? "默认目录"} data-meta-keep="">
          <code
            data-testid="session-header-workspace"
            title={view.workspace ?? "默认目录"}
          >
            {view.workspace ?? "默认目录"}
          </code>
        </span>
        <span data-meta-extra="" data-testid="session-header-id" title={session?.session_id ?? view.shortId}>
          <code>{value(view.shortId)}</code>
        </span>
        <span data-meta-extra="" data-testid="session-header-model">{value(view.model)}</span>
        <span data-meta-extra="" title={`approval=${view.approval ?? ""}`}>
          审批{" "}
          <span
            data-testid="session-header-approval"
            title={`approval=${view.approval ?? ""}`}
          >
            {view.approval === null ? "—" : (APPROVAL_LABEL[view.approval] ?? view.approval)}
          </span>
        </span>
        <span data-meta-extra="" title={`sandbox=${view.sandbox ?? ""}`}>
          沙箱{" "}
          <span
            data-testid="session-header-sandbox"
            title={`sandbox=${view.sandbox ?? ""}`}
          >
            {view.sandbox === null ? "—" : (SANDBOX_LABEL[view.sandbox] ?? view.sandbox)}
          </span>
        </span>
        {view.sandbox === "danger-full-access" ? (
          <span
            data-testid="session-header-danger"
            className="chip-soft danger"
          >
            完全访问
          </span>
        ) : null}
      </div>
      <span
        data-testid="session-header-status"
        data-tone={view.badge.tone}
        title={view.badge.detail ?? view.badge.label}
        className={`status ${TONE_CLASS[view.badge.tone]}`}
      >
        <span
          data-testid="session-header-status-dot"
          aria-hidden="true"
          className="dot"
        />
        {view.badge.label}
      </span>
      </div>
    </div>
  );
}
