import { useState } from "react";
import { relativeTime } from "../core/time";
import type { SessionEntry } from "../runtime/types";
import { useAppStore } from "../stores/app";
import NewSessionPanel from "./NewSessionPanel";
import SettingsPanel from "./SettingsPanel";

const STATUS_STYLE: Record<string, string> = {
  running: "bg-sky-400",
  idle: "bg-neutral-500",
  ended: "bg-neutral-700",
};

function groupByWorkspace(sessions: SessionEntry[]): Array<{
  workspace: string;
  items: SessionEntry[];
}> {
  const groups = new Map<string, SessionEntry[]>();
  for (const session of sessions) {
    const items = groups.get(session.workspace) ?? [];
    items.push(session);
    groups.set(session.workspace, items);
  }
  return [...groups.entries()]
    .map(([workspace, items]) => ({
      workspace,
      items: [...items].sort((left, right) => right.created_at.localeCompare(left.created_at)),
    }))
    .sort((left, right) =>
      (right.items[0]?.created_at ?? "").localeCompare(left.items[0]?.created_at ?? ""),
    );
}

interface Props {
  /** 窄屏（<720px）下是否以覆盖层展开；宽屏始终常显。 */
  open?: boolean;
  onSelect?: () => void;
}

export default function SessionSidebar({ open = false, onSelect }: Props) {
  const sessions = useAppStore((state) => state.sessions);
  const sessionsLoaded = useAppStore((state) => state.sessionsLoaded);
  const sessionsError = useAppStore((state) => state.sessionsError);
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const selectSession = useAppStore((state) => state.selectSession);
  const deleteSession = useAppStore((state) => state.deleteSession);
  const [panelOpen, setPanelOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [confirming, setConfirming] = useState<string | null>(null);

  const groups = groupByWorkspace(sessions.filter((session) => session.depth === 0));

  return (
    <aside
      data-testid="session-sidebar"
      data-open={open}
      className={`flex w-60 shrink-0 flex-col overflow-y-auto border-r border-neutral-800 bg-neutral-950 ${
        open
          ? "max-[719px]:fixed max-[719px]:inset-y-0 max-[719px]:left-0 max-[719px]:z-30 max-[719px]:shadow-xl"
          : "max-[719px]:hidden"
      }`}
    >
      <div className="flex items-center justify-between border-b border-neutral-800 p-3">
        <span className="text-sm font-medium">会话</span>
        <button
          data-testid="new-session-open"
          type="button"
          className="rounded border border-neutral-700 px-2 py-1 text-xs text-neutral-300"
          onClick={() => setPanelOpen((open) => !open)}
        >
          新建
        </button>
      </div>

      {panelOpen ? <NewSessionPanel onClose={() => setPanelOpen(false)} /> : null}

      {sessionsError !== null ? (
        <p data-testid="sessions-error" className="px-3 py-2 text-xs text-red-400">
          {sessionsError}
        </p>
      ) : null}

      {groups.length === 0 ? (
        <p
          data-testid={sessionsLoaded ? undefined : "sessions-loading"}
          className="p-3 text-xs text-neutral-500"
        >
          {sessionsLoaded ? "暂无会话" : "正在加载会话…"}
        </p>
      ) : (
        groups.map((group) => (
          <section
            key={group.workspace}
            data-testid="session-group"
            data-workspace={group.workspace}
            className="border-b border-neutral-900 p-2"
          >
            <h3 className="truncate px-1 pb-1 text-xs text-neutral-500" title={group.workspace}>
              {group.workspace}
            </h3>
            <ul className="space-y-1">
              {group.items.map((session) => (
                <li key={session.session_id} className="rounded bg-neutral-900/50 p-2">
                  <button
                    data-testid={`session-item-${session.session_id}`}
                    data-session-id={session.session_id}
                    data-status={session.status}
                    data-selected={session.session_id === currentSessionId}
                    type="button"
                    title={session.title || session.session_id}
                    className={`flex w-full items-center gap-2 py-1 text-left text-sm ${
                      session.session_id === currentSessionId
                        ? "text-neutral-100"
                        : "text-neutral-400"
                    }`}
                    onClick={() => {
                      selectSession(session.session_id);
                      onSelect?.();
                    }}
                  >
                    <span
                      data-testid={`session-status-${session.session_id}`}
                      className={`h-2 w-2 shrink-0 rounded-full ${
                        STATUS_STYLE[session.status] ?? "bg-neutral-500"
                      }`}
                    />
                    <span className="min-w-0 flex-1 truncate">
                      {session.title || session.session_id}
                    </span>
                    {session.turns > 0 ? (
                      <span
                        data-testid={`session-turns-${session.session_id}`}
                        className="shrink-0 text-xs text-neutral-500"
                      >
                        {session.turns} 轮
                      </span>
                    ) : null}
                  </button>
                  <p
                    data-testid={`session-time-${session.session_id}`}
                    className="pl-4 text-xs text-neutral-600"
                  >
                    {relativeTime(session.created_at, Date.now())}
                  </p>

                  {session.status !== "ended" ? (
                    confirming === session.session_id ? (
                      <div data-testid={`delete-confirm-${session.session_id}`} className="pt-2">
                        <p className="text-xs text-neutral-400">
                          关闭会话（日志仍留在磁盘）？
                        </p>
                        <div className="flex gap-2 pt-1">
                          <button
                            data-testid={`delete-confirm-yes-${session.session_id}`}
                            type="button"
                            className="text-xs text-red-400"
                            onClick={() => {
                              void deleteSession(session.session_id).then(() =>
                                setConfirming(null),
                              );
                            }}
                          >
                            关闭
                          </button>
                          <button
                            type="button"
                            className="text-xs text-neutral-500"
                            onClick={() => setConfirming(null)}
                          >
                            取消
                          </button>
                        </div>
                      </div>
                    ) : (
                      <button
                        data-testid={`session-close-${session.session_id}`}
                        type="button"
                        className="py-1 text-xs text-neutral-500 hover:text-neutral-300"
                        onClick={() => setConfirming(session.session_id)}
                      >
                        关闭
                      </button>
                    )
                  ) : null}
                </li>
              ))}
            </ul>
          </section>
        ))
      )}

      <div className="mt-auto border-t border-neutral-800 p-2">
        <button
          data-testid="settings-open"
          type="button"
          className="w-full rounded border border-neutral-700 px-2 py-1 text-xs text-neutral-300"
          onClick={() => setSettingsOpen((open) => !open)}
        >
          设置
        </button>
        {settingsOpen ? <SettingsPanel onClose={() => setSettingsOpen(false)} /> : null}
      </div>
    </aside>
  );
}
