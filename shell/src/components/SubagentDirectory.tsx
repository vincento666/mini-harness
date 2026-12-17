import { useState } from "react";
import { useAppStore } from "../stores/app";

/** 会话头子代理目录：只列已登记（已收尾）的子会话，点击只读查看（不自动 resume）。 */
export default function SubagentDirectory() {
  const sessions = useAppStore((state) => state.sessions);
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const selectSession = useAppStore((state) => state.selectSession);
  const [open, setOpen] = useState(false);

  const children = sessions.filter(
    (session) => currentSessionId !== null && session.parent_session_id === currentSessionId,
  );
  if (children.length === 0) return null;

  return (
    <div className="relative">
      <button
        type="button"
        data-testid="subagent-directory-toggle"
        aria-expanded={open}
        className="rounded border border-line-strong px-2 py-0.5 text-xs text-neutral-400"
        onClick={() => setOpen((value) => !value)}
      >
        子代理（{children.length}）
      </button>
      {open ? (
        <div
          data-testid="subagent-directory"
          className="absolute right-0 z-popover mt-1 w-60 rounded border border-line-strong bg-surface-raised p-1 shadow-float"
        >
          {children.map((child) => (
            <button
              key={child.session_id}
              type="button"
              data-testid="subagent-entry"
              data-session-id={child.session_id}
              className="flex w-full items-center justify-between gap-2 rounded px-2 py-1 text-left text-xs text-neutral-300 hover:bg-neutral-800"
              onClick={() => selectSession(child.session_id)}
            >
              <span className="truncate">{child.title || child.session_id}</span>
              <span className="shrink-0 text-neutral-500">{child.status}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
