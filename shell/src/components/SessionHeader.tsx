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
}

function value(input: string | null): string {
  return input ?? "—";
}

export default function SessionHeader({ session, records, decidedApprovals }: Props) {
  const view = deriveSessionHeader(records, session, decidedApprovals);
  return (
    <div data-testid="session-header" className="session-head">
      <div className="grow">
        <div data-testid="canvas-current" title={view.title} className="session-title">
          {view.title}
        </div>
        <div className="session-sub">
          <span title={view.workspace ?? "默认目录"}>
            <code
              data-testid="session-header-workspace"
              title={view.workspace ?? "默认目录"}
            >
              {view.workspace ?? "默认目录"}
            </code>
          </span>
          <span data-testid="session-header-id" title={session?.session_id ?? view.shortId}>
            <code>{value(view.shortId)}</code>
          </span>
          <span data-testid="session-header-model">{value(view.model)}</span>
          <span title={`approval=${view.approval ?? ""}`}>
            审批{" "}
            <span
              data-testid="session-header-approval"
              title={`approval=${view.approval ?? ""}`}
            >
              {view.approval === null ? "—" : (APPROVAL_LABEL[view.approval] ?? view.approval)}
            </span>
          </span>
          <span title={`sandbox=${view.sandbox ?? ""}`}>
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
      </div>
      <div className="flex flex-none items-center gap-2">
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
