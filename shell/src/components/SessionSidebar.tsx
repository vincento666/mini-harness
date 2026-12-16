import { useState } from "react";
import { derivePhase } from "../core/phases";
import { sessionBadge, type SessionTone } from "../core/session-view";
import { relativeTime } from "../core/time";
import { groupSessions, planSessionBody, sliceGroup, type Preset } from "../core/workspaces";
import { useAppStore } from "../stores/app";
import Dialog from "./Dialog";
import Icon from "./icons";
import IconButton from "./IconButton";
import NewSessionPanel from "./NewSessionPanel";
import NewWorkspacePanel from "./NewWorkspacePanel";
import Popover from "./Popover";
import SettingsPanel from "./SettingsPanel";

const TONE_STYLE: Record<SessionTone, string> = {
  pending: "bg-amber-400",
  running: "bg-sky-400",
  idle: "bg-fg-muted",
  ended: "bg-line-strong",
};

const PAGE = 5;

const PRESETS: Array<[Preset, string]> = [
  ["standard", "标准"],
  ["readonly", "只读"],
  ["full", "完全访问"],
];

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
  const projection = useAppStore((state) => state.projection);
  const decidedApprovals = useAppStore((state) => state.decidedApprovals);
  const selectSession = useAppStore((state) => state.selectSession);
  const deleteSession = useAppStore((state) => state.deleteSession);
  const workspaceState = useAppStore((state) => state.workspaceState);
  const selectedWorkspaceId = useAppStore((state) => state.selectedWorkspaceId);
  const workspaceErrors = useAppStore((state) => state.workspaceErrors);
  const settings = useAppStore((state) => state.settings);
  const capabilities = useAppStore((state) => state.health?.capabilities ?? null);
  const selectWorkspace = useAppStore((state) => state.selectWorkspace);
  const createSessionInWorkspace = useAppStore((state) => state.createSessionInWorkspace);
  const updateWorkspace = useAppStore((state) => state.updateWorkspace);
  const removeWorkspace = useAppStore((state) => state.removeWorkspace);

  const [panelOpen, setPanelOpen] = useState(false);
  const [workspacePanelOpen, setWorkspacePanelOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [limits, setLimits] = useState<Record<string, number>>({});
  const [menu, setMenu] = useState<{ key: string; anchor: DOMRect } | null>(null);
  const [sessionMenu, setSessionMenu] = useState<{ id: string; anchor: DOMRect } | null>(null);
  const [editing, setEditing] = useState<{ id: string; mode: "rename" | "defaults" } | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftPreset, setDraftPreset] = useState<Preset>("standard");
  const [draftModel, setDraftModel] = useState("");

  const groups = groupSessions(sessions, workspaceState);

  function copySessionId(sessionId: string) {
    setSessionMenu(null);
    void navigator.clipboard.writeText(sessionId).catch(() => undefined);
  }

  function createIn(workspaceId: string | null) {
    selectWorkspace(workspaceId);
    void createSessionInWorkspace(workspaceId);
  }

  function startRename(id: string) {
    const target = workspaceState.workspaces.find((item) => item.id === id);
    setDraftTitle(target?.title ?? "");
    setEditing({ id, mode: "rename" });
    setMenu(null);
  }

  function startDefaults(id: string) {
    const target = workspaceState.workspaces.find((item) => item.id === id);
    setDraftPreset(target?.defaults.preset ?? "standard");
    setDraftModel(target?.defaults.model ?? "");
    setEditing({ id, mode: "defaults" });
    setMenu(null);
  }

  function saveEditing() {
    if (editing === null) return;
    if (editing.mode === "rename") {
      updateWorkspace(editing.id, { title: draftTitle.trim() });
    } else {
      updateWorkspace(editing.id, {
        defaults: { preset: draftPreset, model: draftModel.trim() },
      });
    }
    setEditing(null);
  }

  return (
    <aside
      data-testid="session-sidebar"
      data-open={open}
      className={`flex w-60 shrink-0 flex-col overflow-y-auto border-r border-line bg-surface ${
        open
          ? "max-[719px]:fixed max-[719px]:inset-y-0 max-[719px]:left-0 max-[719px]:z-drawer max-[719px]:shadow-panel"
          : "max-[719px]:hidden"
      }`}
    >
      <div
        data-testid="sidebar-header"
        className="flex items-center justify-between border-b border-line px-2 py-1"
      >
        <span className="px-1 text-sm font-medium">会话</span>
        <div className="flex items-center">
          <IconButton
            dense
            label="新建会话"
            icon="plus"
            testId="new-session-open"
            onClick={() => createIn(selectedWorkspaceId)}
          />
          <IconButton
            dense
            label="自定义新建会话"
            icon="edit"
            testId="new-session-custom"
            onClick={() => setPanelOpen((value) => !value)}
          />
          <IconButton
            dense
            label="新建分组"
            icon="folder-plus"
            testId="new-workspace-open"
            onClick={() => setWorkspacePanelOpen((value) => !value)}
          />
          <IconButton
            dense
            label="设置"
            icon="gear"
            testId="settings-open"
            onClick={() => setSettingsOpen((value) => !value)}
          />
        </div>
      </div>

      {sessionsError !== null ? (
        <p data-testid="sessions-error" className="px-3 py-2 text-xs text-red-400">
          {sessionsError}
        </p>
      ) : null}

      {groups.every((group) => group.total === 0) ? (
        <p
          data-testid={sessionsLoaded ? undefined : "sessions-loading"}
          className="p-3 text-xs text-fg-muted"
        >
          {sessionsLoaded ? "暂无会话" : "正在加载会话…"}
        </p>
      ) : null}

      {groups.map((group) => {
          const ungrouped = group.key === "ungrouped";
          const workspace = ungrouped
            ? null
            : workspaceState.workspaces.find((item) => item.id === group.key) ?? null;
          const fallbackReason =
            workspace === null
              ? null
              : planSessionBody(workspace, settings, capabilities).fallbackReason;
          const error = workspaceErrors[group.key] ?? null;
          const selected = ungrouped
            ? selectedWorkspaceId === null
            : selectedWorkspaceId === group.key;
          const limit = limits[group.key] ?? PAGE;
          const visible = sliceGroup(group.items, limit);
          return (
            <section
              key={group.key}
              data-testid="session-group"
              data-workspace={group.path ?? ""}
              data-ungrouped={ungrouped ? "true" : undefined}
              className="group border-b border-line p-2"
            >
              <div className="flex min-h-7 items-center gap-1">
                <button
                  data-testid={`workspace-select-${group.key}`}
                  data-selected={selected}
                  type="button"
                  title={group.path ?? group.title}
                  className={`flex min-w-0 flex-1 items-center gap-1 px-1 py-1 text-left text-xs ${
                    selected ? "text-fg" : "text-fg-muted"
                  }`}
                  onClick={() => {
                    selectWorkspace(ungrouped ? null : group.key);
                    onSelect?.();
                  }}
                >
                  <Icon name="folder" className="shrink-0" />
                  <span className="truncate">{group.title}</span>
                </button>

                {ungrouped ? null : (
                  <span data-popover-anchor className="hidden shrink-0 items-center gap-1 group-hover:flex">
                    <IconButton
                      dense
                      label={`在「${group.title}」新建会话`}
                      icon="plus"
                      testId={`new-session-in-${group.key}`}
                      disabled={error !== null}
                      onClick={() => createIn(group.key)}
                    />
                    <IconButton
                      dense
                      label={`「${group.title}」分组菜单`}
                      icon="more"
                      testId={`workspace-menu-${group.key}`}
                      haspopup="menu"
                      expanded={menu?.key === group.key}
                      onClick={(event) => {
                        const anchor = event.currentTarget.getBoundingClientRect();
                        setMenu((current) =>
                          current?.key === group.key ? null : { key: group.key, anchor },
                        );
                      }}
                    />
                  </span>
                )}

                {fallbackReason === null ? null : (
                  <span
                    data-testid={`workspace-fallback-${group.key}`}
                    title={fallbackReason}
                    className="shrink-0 text-xs text-amber-400"
                  >
                    已回落
                  </span>
                )}
                {error === null ? null : (
                  <span
                    data-testid={`workspace-error-${group.key}`}
                    title={error}
                    className="shrink-0 text-xs text-red-400"
                  >
                    不可用
                  </span>
                )}
              </div>

              {menu?.key === group.key ? (
                <Popover
                  anchor={menu.anchor}
                  testId={`workspace-menu-panel-${group.key}`}
                  onClose={() => setMenu(null)}
                >
                  <button
                    role="menuitem"
                    data-testid={`workspace-rename-${group.key}`}
                    type="button"
                    className="block w-full rounded px-2 py-1 text-left text-xs text-fg-secondary hover:bg-surface-hover hover:text-fg"
                    onClick={() => startRename(group.key)}
                  >
                    改分组名
                  </button>
                  <button
                    role="menuitem"
                    data-testid={`workspace-defaults-${group.key}`}
                    type="button"
                    className="block w-full rounded px-2 py-1 text-left text-xs text-fg-secondary hover:bg-surface-hover hover:text-fg"
                    onClick={() => startDefaults(group.key)}
                  >
                    改分组默认值
                  </button>
                  <button
                    role="menuitem"
                    data-testid={`workspace-set-default-${group.key}`}
                    type="button"
                    className="block w-full rounded px-2 py-1 text-left text-xs text-fg-secondary hover:bg-surface-hover hover:text-fg"
                    onClick={() => {
                      selectWorkspace(group.key);
                      setMenu(null);
                    }}
                  >
                    设为默认分组
                  </button>
                  <button
                    role="menuitem"
                    data-testid={`workspace-remove-${group.key}`}
                    type="button"
                    className="block w-full rounded px-2 py-1 text-left text-xs text-red-400 hover:bg-surface-hover"
                    onClick={() => {
                      removeWorkspace(group.key);
                      setMenu(null);
                    }}
                  >
                    移除
                  </button>
                </Popover>
              ) : null}

              {editing !== null && editing.id === group.key ? (
                <div className="space-y-1 px-1 py-1">
                  {editing.mode === "rename" ? (
                    <input
                      data-testid={`workspace-rename-input-${group.key}`}
                      className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs"
                      value={draftTitle}
                      onChange={(event) => setDraftTitle(event.target.value)}
                    />
                  ) : (
                    <div className="space-y-1">
                      <div className="flex gap-1">
                        {PRESETS.map(([value, label]) => (
                          <button
                            key={value}
                            data-testid={`workspace-defaults-preset-${group.key}-${value}`}
                            data-active={draftPreset === value}
                            type="button"
                            className={`rounded border px-2 py-1 text-xs ${
                              draftPreset === value
                                ? "border-line-strong text-fg"
                                : "border-line-strong text-fg-secondary"
                            }`}
                            onClick={() => setDraftPreset(value)}
                          >
                            {label}
                          </button>
                        ))}
                      </div>
                      <input
                        data-testid={`workspace-defaults-model-${group.key}`}
                        className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs"
                        placeholder="model（留空回落全局默认）"
                        value={draftModel}
                        onChange={(event) => setDraftModel(event.target.value)}
                      />
                    </div>
                  )}
                  <div className="flex gap-2">
                    <button
                      data-testid={`workspace-${editing.mode}-save-${group.key}`}
                      type="button"
                      className="text-xs text-fg"
                      onClick={saveEditing}
                    >
                      保存
                    </button>
                    <button
                      type="button"
                      className="text-xs text-fg-muted"
                      onClick={() => setEditing(null)}
                    >
                      取消
                    </button>
                  </div>
                </div>
              ) : null}

              <ul className="space-y-1 pt-1">
                {visible.map((session) => {
                  const isCurrent = session.session_id === currentSessionId;
                  const badge = sessionBadge(
                    session.status,
                    isCurrent ? derivePhase(projection.records, decidedApprovals) : null,
                  );
                  const label = session.title || session.session_id;
                  return (
                    <li
                      key={session.session_id}
                      data-session-menu-root={session.session_id}
                      data-menu-open={sessionMenu?.id === session.session_id ? "true" : "false"}
                      className={`group/session rounded ${
                        sessionMenu?.id === session.session_id
                          ? "bg-surface-hover"
                          : "hover:bg-surface-hover focus-within:bg-surface-hover"
                      }`}
                    >
                      <div className="flex min-h-7 items-center gap-2 px-1.5" data-row-part="content">
                        <button
                          data-testid={`session-item-${session.session_id}`}
                          data-session-id={session.session_id}
                          data-status={session.status}
                          data-selected={isCurrent}
                          type="button"
                          title={`${badge.label} · ${label}`}
                          className={`flex min-h-7 min-w-0 flex-1 items-center gap-2 text-left text-13 ${
                            isCurrent ? "text-fg" : "text-fg-secondary"
                          }`}
                          onClick={() => {
                            selectSession(session.session_id);
                            onSelect?.();
                          }}
                        >
                          <span
                            data-testid={`session-status-${session.session_id}`}
                            data-tone={badge.tone}
                            aria-hidden="true"
                            className={`h-2 w-2 shrink-0 rounded-full ${TONE_STYLE[badge.tone]}`}
                          />
                          <span
                            data-testid={`session-status-label-${session.session_id}`}
                            className="sr-only"
                          >
                            {badge.label}
                          </span>
                          <span className="min-w-0 flex-1 truncate">{label}</span>
                        </button>
                        <span
                          data-popover-anchor
                          className="relative grid shrink-0 items-center justify-items-end"
                        >
                          <span
                            data-testid={`session-time-${session.session_id}`}
                            className={`col-start-1 row-start-1 text-xs text-fg-muted tabular-nums ${
                              sessionMenu?.id === session.session_id
                                ? "invisible"
                                : "group-hover/session:invisible group-focus-within/session:invisible"
                            }`}
                          >
                            {relativeTime(session.created_at, Date.now())}
                          </span>
                          <span
                            data-testid={`session-menu-anchor-${session.session_id}`}
                            className={`col-start-1 row-start-1 inline-flex ${
                              sessionMenu?.id === session.session_id
                                ? "visible"
                                : "invisible group-hover/session:visible group-focus-within/session:visible"
                            }`}
                          >
                            <IconButton
                              dense
                              label={`「${label}」会话菜单`}
                              icon="more"
                              testId={`session-menu-${session.session_id}`}
                              haspopup="menu"
                              expanded={sessionMenu?.id === session.session_id}
                              onClick={(event) => {
                                const anchor = event.currentTarget.getBoundingClientRect();
                                setSessionMenu((current) =>
                                  current?.id === session.session_id
                                    ? null
                                    : { id: session.session_id, anchor },
                                );
                              }}
                            />
                          </span>
                        </span>
                      </div>
                      {sessionMenu?.id === session.session_id ? (
                        <Popover
                          anchor={sessionMenu.anchor}
                          testId={`session-menu-panel-${session.session_id}`}
                          onClose={() => setSessionMenu(null)}
                        >
                          <button
                            role="menuitem"
                            data-testid={`session-menu-copy-${session.session_id}`}
                            type="button"
                            className="block w-full rounded px-2 py-1 text-left text-xs text-fg-secondary hover:bg-surface-hover hover:text-fg"
                            onClick={() => copySessionId(session.session_id)}
                          >
                            复制会话 ID
                          </button>
                          {session.status === "ended" ? null : (
                            <button
                              role="menuitem"
                              data-testid={`session-menu-close-${session.session_id}`}
                              type="button"
                              className="block w-full rounded px-2 py-1 text-left text-xs text-red-400 hover:bg-surface-hover"
                              onClick={() => {
                                setSessionMenu(null);
                                setConfirming(session.session_id);
                              }}
                            >
                              关闭会话
                            </button>
                          )}
                        </Popover>
                      ) : null}
                      {session.status !== "ended" && confirming === session.session_id ? (
                        <div data-testid={`delete-confirm-${session.session_id}`} className="pt-2">
                          <p className="text-xs text-fg-secondary">关闭会话（日志仍留在磁盘）？</p>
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
                              className="text-xs text-fg-muted"
                              onClick={() => setConfirming(null)}
                            >
                              取消
                            </button>
                          </div>
                        </div>
                      ) : null}
                    </li>
                  );
                })}
              </ul>

              {group.total > limit ? (
                <button
                  data-testid={`group-show-more-${group.key}`}
                  type="button"
                  className="px-1 pt-1 text-xs text-fg-muted hover:text-fg"
                  onClick={() =>
                    setLimits((current) => ({ ...current, [group.key]: limit + PAGE }))
                  }
                >
                  显示更多（共 {group.total} 条）
                </button>
              ) : null}
            </section>
          );
        })}

      {panelOpen ? (
        <Dialog
          labelId="new-session-title"
          testId="new-session-dialog"
          onClose={() => setPanelOpen(false)}
        >
          <NewSessionPanel onClose={() => setPanelOpen(false)} />
        </Dialog>
      ) : null}
      {workspacePanelOpen ? (
        <Dialog
          labelId="new-workspace-title"
          testId="new-workspace-dialog"
          onClose={() => setWorkspacePanelOpen(false)}
        >
          <NewWorkspacePanel onCreated={() => setWorkspacePanelOpen(false)} />
        </Dialog>
      ) : null}
      {settingsOpen ? (
        <Dialog
          labelId="settings-title"
          testId="settings-dialog"
          onClose={() => setSettingsOpen(false)}
        >
          <SettingsPanel />
        </Dialog>
      ) : null}
    </aside>
  );
}
