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

const TONE_STYLE: Record<SessionTone, string> = {
  pending: "border-amber-500/40 text-amber-400",
  running: "border-sky-500/40 text-sky-400",
  idle: "border-neutral-700 text-neutral-400",
  ended: "border-neutral-800 text-neutral-500",
};

const DOT_STYLE: Record<SessionTone, string> = {
  pending: "bg-amber-400",
  running: "bg-sky-400",
  idle: "bg-neutral-500",
  ended: "bg-neutral-700",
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
    <div
      data-testid="session-header"
      className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs"
    >
      <p
        data-testid="canvas-current"
        title={view.title}
        className="min-w-0 max-w-[16rem] truncate text-neutral-200"
      >
        {view.title}
      </p>
      <span
        data-testid="session-header-id"
        title={session?.session_id ?? view.shortId}
        className="shrink-0 font-mono text-neutral-500"
      >
        {value(view.shortId)}
      </span>
      <span
        data-testid="session-header-workspace"
        title={view.workspace ?? "宿主默认目录"}
        className="min-w-0 max-w-[16rem] truncate text-neutral-500"
      >
        {view.workspace ?? "宿主默认目录"}
      </span>
      <span data-testid="session-header-model" className="shrink-0 text-neutral-500">
        {value(view.model)}
      </span>
      <span
        data-testid="session-header-approval"
        title={`approval=${view.approval ?? ""}`}
        className="shrink-0 text-neutral-500"
      >
        {view.approval === null ? "—" : (APPROVAL_LABEL[view.approval] ?? view.approval)}
      </span>
      <span
        data-testid="session-header-sandbox"
        title={`sandbox=${view.sandbox ?? ""}`}
        className="shrink-0 text-neutral-500"
      >
        {view.sandbox === null ? "—" : (SANDBOX_LABEL[view.sandbox] ?? view.sandbox)}
      </span>
      {view.sandbox === "danger-full-access" ? (
        <span
          data-testid="session-header-danger"
          className="shrink-0 rounded border border-red-500/40 px-1 text-red-400"
        >
          完全访问
        </span>
      ) : null}
      <span
        data-testid="session-header-status"
        data-tone={view.badge.tone}
        title={view.badge.detail ?? view.badge.label}
        className={`flex shrink-0 items-center gap-1 rounded border px-1 ${
          TONE_STYLE[view.badge.tone]
        }`}
      >
        <span
          data-testid="session-header-status-dot"
          aria-hidden="true"
          className={`h-1.5 w-1.5 rounded-full ${DOT_STYLE[view.badge.tone]}`}
        />
        {view.badge.label}
      </span>
      {session?.status === "ended" ? (
        <span
          data-testid="readonly-badge"
          className="shrink-0 rounded border border-neutral-700 px-1 text-neutral-400"
        >
          只读回放
        </span>
      ) : null}
    </div>
  );
}
