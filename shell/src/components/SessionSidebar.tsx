import { Fragment, useEffect, useMemo, useState, type CSSProperties } from "react";
import { derivePhase } from "../core/phases";
import { sessionBadge, type SessionTone } from "../core/session-view";
import { relativeTime } from "../core/time";
import { groupSessions, planSessionBody, sliceGroup, type Preset } from "../core/workspaces";
import { loadArchived, saveArchived } from "../runtime/prefs";
import { useAppStore } from "../stores/app";
import { useScheduleStore } from "../stores/schedule";
import Dialog from "./Dialog";
import Icon, { type IconName } from "./icons";
import IconButton from "./IconButton";
import KapokIcon from "./KapokIcon";
import NewWorkspacePanel from "./NewWorkspacePanel";
import Popover from "./Popover";
import SettingsPanel from "./SettingsPanel";
import UpdatePanel from "./UpdatePanel";

const TONE_STYLE: Record<SessionTone, string> = {
  pending: "pending bg-amber-400",
  running: "running bg-sky-400",
  idle: "idle bg-fg-muted",
  ended: "ended bg-line-strong",
};

const PAGE = 5;

const PRESETS: Array<[Preset, string]> = [
  ["standard", "标准"],
  ["readonly", "只读"],
  ["full", "完全访问"],
];

const FEEDBACK_URL =
  "https://github.com/vincento666/mini-harness/issues/new?title=%5BUI%5D%20Sunday%20%E5%8F%8D%E9%A6%88";

type GroupMode = "grouped" | "tree" | "flat";
type SortMode = "recent" | "manual";
type ArchiveFilter = "hide" | "all" | "only";

/** 视图菜单三组（图 2）：分组方式 / 排序方式 / 筛选会话。 */
const GROUP_MODES: Array<[GroupMode, string, IconName]> = [
  ["grouped", "按工作区", "folder"],
  ["tree", "按工作区树", "folder-tree"],
  ["flat", "单列表", "list"],
];

const SORT_MODES: Array<[SortMode, string, IconName]> = [
  ["manual", "手动排序", "sort"],
  ["recent", "最近更新", "clock"],
];

const ARCHIVE_FILTERS: Array<[ArchiveFilter, string, IconName]> = [
  ["hide", "隐藏已归档", "archive"],
  ["all", "全部对话（显示已归档）", "history"],
  ["only", "仅显示已归档", "archive"],
];

interface Props {
  /** 窄屏（<900px）下是否以覆盖层展开；宽屏始终常显。 */
  open?: boolean;
  onSelect?: () => void;
  /** 桌面端收起左栏；窄屏仍走顶部开关与遮罩。 */
  onCollapse?: () => void;
}

export default function SessionSidebar({ open = false, onSelect, onCollapse }: Props) {
  const sessions = useAppStore((state) => state.sessions);
  const sessionsLoaded = useAppStore((state) => state.sessionsLoaded);
  const sessionsError = useAppStore((state) => state.sessionsError);
  const createError = useAppStore((state) => state.createError);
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
  const openRightRail = useAppStore((state) => state.openRightRail);
  const scheduleOpen = useScheduleStore((state) => state.open);

  const [workspacePanelOpen, setWorkspacePanelOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  /** 视图菜单：会话怎么分组、怎么排、归档怎么筛；选择立即生效（图 2）。 */
  const [groupMode, setGroupMode] = useState<GroupMode>("grouped");
  const [sortMode, setSortMode] = useState<SortMode>("recent");
  const [archiveFilter, setArchiveFilter] = useState<ArchiveFilter>("hide");
  const [archived, setArchived] = useState<readonly string[]>(() => loadArchived());
  const [viewMenu, setViewMenu] = useState<DOMRect | null>(null);
  const [collapsed, setCollapsed] = useState<ReadonlySet<string>>(() => new Set<string>());
  const [confirming, setConfirming] = useState<string | null>(null);
  const [limits, setLimits] = useState<Record<string, number>>({});
  const [menu, setMenu] = useState<{ key: string; anchor: DOMRect } | null>(null);
  const [sessionMenu, setSessionMenu] = useState<{ id: string; anchor: DOMRect } | null>(null);
  const [editing, setEditing] = useState<{ id: string; mode: "rename" | "defaults" } | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftPreset, setDraftPreset] = useState<Preset>("standard");
  const [draftModel, setDraftModel] = useState("");

  const archivedSet = useMemo(() => new Set(archived), [archived]);
  /** 宿主没有归档字段：归档是壳侧标记，这里按「显示 / 隐藏 / 只看归档」筛。 */
  const visibleSessions = useMemo(
    () =>
      sessions.filter((session) => {
        const isArchived = archivedSet.has(session.session_id);
        if (archiveFilter === "only") return isArchived;
        if (archiveFilter === "all") return true;
        return !isArchived;
      }),
    [sessions, archivedSet, archiveFilter],
  );
  const groups = groupSessions(visibleSessions, workspaceState, sortMode);
  const needle = query.trim().toLowerCase();
  const filtered = useMemo(
    () =>
      groups.map((group) => ({
        ...group,
        items:
          needle === ""
            ? group.items
            : group.items.filter(
                (session) =>
                  session.title.toLowerCase().includes(needle) ||
                  session.session_id.toLowerCase().includes(needle),
              ),
      })),
    [groups, needle],
  );

  // 子代理子会话按父会话归拢（1.2，design F4）：只嵌一层，不进工作区分组。
  const childrenOf = useMemo(() => {
    const map = new Map<string, (typeof sessions)[number][]>();
    for (const session of visibleSessions) {
      if (session.depth <= 0 || session.parent_session_id === null) continue;
      const list = map.get(session.parent_session_id) ?? [];
      list.push(session);
      map.set(session.parent_session_id, list);
    }
    for (const list of map.values()) {
      list.sort((left, right) => left.created_at.localeCompare(right.created_at));
    }
    return map;
  }, [visibleSessions]);

  useEffect(() => {
    if (!profileOpen) return;
    const close = (event: MouseEvent) => {
      if (
        event.target instanceof Element &&
        event.target.closest(".profile-wrap") !== null
      ) {
        return;
      }
      if (document.querySelector('[role="dialog"]') !== null) return;
      setProfileOpen(false);
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape" && document.querySelector('[role="dialog"]') === null) {
        setProfileOpen(false);
      }
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", key);
    };
  }, [profileOpen]);

  function copySessionId(sessionId: string) {
    setSessionMenu(null);
    void navigator.clipboard.writeText(sessionId).catch(() => undefined);
  }

  function createIn(workspaceId: string | null) {
    useScheduleStore.getState().closeAssistant();
    selectWorkspace(workspaceId);
    void createSessionInWorkspace(workspaceId);
  }

  function openSchedule() {
    useScheduleStore.getState().openAssistant();
    openRightRail("schedule");
    onSelect?.();
  }

  function toggleArchive(sessionId: string) {
    setArchived((current) => {
      const next = current.includes(sessionId)
        ? current.filter((id) => id !== sessionId)
        : [...current, sessionId];
      saveArchived(next);
      return next;
    });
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

  function toggleGroup(key: string) {
    setCollapsed((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function openFeedback() {
    setProfileOpen(false);
    window.open(FEEDBACK_URL, "_blank", "noopener,noreferrer");
  }

  const hasAny = groups.some((group) => group.total > 0);

  return (
    <aside
      data-testid="session-sidebar"
      data-open={open}
      className="sidebar"
    >
      <div className="side-top">
        {onCollapse === undefined ? null : (
          <div className="side-topbar">
            <button type="button" data-testid="sidebar-collapse" aria-label="收起侧栏" title="收起侧栏" className="icon-btn" onClick={onCollapse}><Icon name="panel-left" size={15} /></button>
          </div>
        )}
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <KapokIcon running={false} className="text-[color:var(--brand-kapok)]" />
          </span>
          <span className="wordmark" data-testid="wordmark">
            Sunday
          </span>
        </div>

        <div className="side-menu-sec">
          <button
            className="new-session-btn"
            type="button"
            data-testid="new-session-open"
            aria-label="新会话"
            title="新会话"
            onClick={() => createIn(selectedWorkspaceId)}
          >
            <span className="icon" aria-hidden="true" style={{ width: 16, height: 16 }}>
              <Icon name="plus" size={16} />
            </span>
            <span>新会话</span>
          </button>
          <button
            type="button"
            data-testid="schedule-open"
            aria-label="日程"
            aria-pressed={scheduleOpen}
            className="sched-plain"
            onClick={openSchedule}
          >
            <span className="icon" aria-hidden="true" style={{ width: 14, height: 14 }}>
              <Icon name="cal" size={14} />
            </span>
            <span>日程</span>
          </button>
        </div>

        <div data-testid="sidebar-header" className="side-head">
          <span className="side-title">工作区</span>
          <span className="side-actions">
            <IconButton
              dense
              className="icon-btn"
              label="搜索会话"
              icon="search"
              testId="sessions-search-open"
              onClick={() => setSearchOpen((value) => !value)}
            />
            <IconButton
              dense
              className="icon-btn"
              label="视图选项"
              title="视图选项（分组 / 排序 / 高级新建会话）"
              icon="sliders"
              testId="group-view-toggle"
              haspopup="menu"
              expanded={viewMenu !== null}
              pressed={groupMode === "flat"}
              onClick={(event) => {
                const anchor = event.currentTarget.getBoundingClientRect();
                setViewMenu((current) => (current === null ? anchor : null));
              }}
            />
            <IconButton
              dense
              className="icon-btn"
              label="新建分组"
              icon="folder-plus"
              testId="new-workspace-open"
              onClick={() => setWorkspacePanelOpen((value) => !value)}
            />
          {viewMenu === null ? null : (
            <Popover
              anchor={viewMenu}
              testId="view-menu"
              onClose={() => setViewMenu(null)}
            >
              <p className="menu-label">分组方式</p>
              {GROUP_MODES.map(([value, label, icon]) => (
                <button
                  key={value}
                  role="menuitemradio"
                  aria-checked={groupMode === value}
                  data-testid={`view-mode-${value}`}
                  type="button"
                  className={`menu-item${groupMode === value ? " selected" : ""}`}
                  onClick={() => {
                    setGroupMode(value);
                    setViewMenu(null);
                  }}
                >
                  <Icon name={icon} size={14} />
                  <span className="grow">{label}</span>
                  <span className="check" aria-hidden="true">
                    <Icon name="check" size={14} />
                  </span>
                </button>
              ))}
              <div className="menu-sep" />
              <p className="menu-label">排序方式</p>
              {SORT_MODES.map(([value, label, icon]) => (
                <button
                  key={value}
                  role="menuitemradio"
                  aria-checked={sortMode === value}
                  data-testid={`view-sort-${value}`}
                  type="button"
                  className={`menu-item${sortMode === value ? " selected" : ""}`}
                  onClick={() => {
                    setSortMode(value);
                    setViewMenu(null);
                  }}
                >
                  <Icon name={icon} size={14} />
                  <span className="grow">{label}</span>
                  <span className="check" aria-hidden="true">
                    <Icon name="check" size={14} />
                  </span>
                </button>
              ))}
              <div className="menu-sep" />
              <p className="menu-label">筛选会话</p>
              {ARCHIVE_FILTERS.map(([value, label, icon]) => (
                <button
                  key={value}
                  role="menuitemradio"
                  aria-checked={archiveFilter === value}
                  data-testid={`view-filter-${value}`}
                  type="button"
                  className={`menu-item${archiveFilter === value ? " selected" : ""}`}
                  onClick={() => {
                    setArchiveFilter(value);
                    setViewMenu(null);
                  }}
                >
                  <Icon name={icon} size={14} />
                  <span className="grow">{label}</span>
                  <span className="check" aria-hidden="true">
                    <Icon name="check" size={14} />
                  </span>
                </button>
              ))}
            </Popover>
          )}
          </span>
        </div>

        {searchOpen ? (
          <label className="menu-search">
            <Icon name="search" size={14} />
            <input
              data-testid="sessions-search"
              value={query}
              autoFocus
              placeholder="搜索会话…"
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
        ) : null}
      </div>

      {sessionsError !== null ? (
        <p data-testid="sessions-error" className="px-3 py-2 text-xs text-red-400">
          {sessionsError}
        </p>
      ) : null}
      {createError !== null ? (
        <p data-testid="create-error" className="px-3 py-2 text-xs text-red-400">
          {createError}
        </p>
      ) : null}

      {!hasAny ? (
        <p
          data-testid={sessionsLoaded ? undefined : "sessions-loading"}
          className="px-3 py-2 text-xs text-fg-muted"
        >
          {sessionsLoaded ? "暂无会话" : "正在加载会话…"}
        </p>
      ) : null}

      <div
        className={`session-groups${groupMode === "flat" ? " is-flat" : ""}${
          groupMode === "tree" ? " is-tree" : ""
        }`}
      >
        {filtered.map((group) => {
          const ungrouped = group.key === "ungrouped";
          const isCollapsed = !ungrouped && collapsed.has(group.key);
          const treeDepth =
            groupMode === "tree" && group.path !== null
              ? Math.max(0, group.path.split("/").filter(Boolean).length - 1)
              : 0;
          const workspace = ungrouped
            ? null
            : (workspaceState.workspaces.find((item) => item.id === group.key) ?? null);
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
          const total = needle === "" ? group.total : group.items.length;
          if (needle !== "" && total === 0) return null;
          return (
            <section
              key={group.key}
              data-testid="session-group"
              data-workspace={group.path ?? ""}
              data-ungrouped={ungrouped ? "true" : undefined}
              data-depth={treeDepth}
              style={groupMode === "tree" ? ({ "--tree-depth": treeDepth } as CSSProperties) : undefined}
              className={`session-group${isCollapsed ? " is-collapsed" : ""}`}
            >
              <div className="group-head">
                <button
                  data-testid={`workspace-select-${group.key}`}
                  data-selected={selected}
                  type="button"
                  title={group.path ?? group.title}
                  aria-expanded={ungrouped ? undefined : !isCollapsed}
                  className="group-toggle"
                  onClick={() => {
                    selectWorkspace(ungrouped ? null : group.key);
                    if (!ungrouped) toggleGroup(group.key);
                    onSelect?.();
                  }}
                >
                  {ungrouped ? null : (
                    <span className="group-chev">
                      <Icon name="chevron" size={11} />
                    </span>
                  )}
                  <span className="group-icon">
                    <Icon name="folder" size={13} />
                  </span>
                  <span className="group-name">{group.title}</span>
                  <span className="group-count">{total}</span>
                </button>

                <span className="group-actions">
                  {ungrouped ? null : (
                    <IconButton
                      dense
                      label={`在「${group.title}」新建会话`}
                      title={`在「${group.title}」新建会话`}
                      icon="plus"
                      testId={`workspace-new-session-${group.key}`}
                      onClick={(event) => {
                        event.stopPropagation();
                        createIn(group.key);
                      }}
                    />
                  )}
                  {ungrouped ? null : (
                    <IconButton
                      dense
                      label={`「${group.title}」分组菜单`}
                      title={`「${group.title}」分组菜单`}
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
                  )}
                </span>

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
                    className="menu-item"
                    onClick={() => startRename(group.key)}
                  >
                    改分组名
                  </button>
                  <button
                    role="menuitem"
                    data-testid={`workspace-defaults-${group.key}`}
                    type="button"
                    className="menu-item"
                    onClick={() => startDefaults(group.key)}
                  >
                    改分组默认值
                  </button>
                  <button
                    role="menuitem"
                    data-testid={`workspace-set-default-${group.key}`}
                    type="button"
                    className="menu-item"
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
                    className="menu-item text-red-400"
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
                      className="input"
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
                            className={`segment${draftPreset === value ? " active" : ""}`}
                            onClick={() => setDraftPreset(value)}
                          >
                            {label}
                          </button>
                        ))}
                      </div>
                      <input
                        data-testid={`workspace-defaults-model-${group.key}`}
                        className="input"
                        placeholder="模型名（留空使用全局默认）"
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

              <div className="group-body">
                {visible.map((session) => {
                  const isCurrent = session.session_id === currentSessionId;
                  const badge = sessionBadge(
                    session.status,
                    isCurrent ? derivePhase(projection.records, decidedApprovals) : null,
                  );
                  const label = session.title || session.session_id;
                  const openMenu = sessionMenu?.id === session.session_id;
                  const kids = (childrenOf.get(session.session_id) ?? []).filter(
                    (child) =>
                      needle === "" ||
                      child.title.toLowerCase().includes(needle) ||
                      child.session_id.toLowerCase().includes(needle),
                  );
                  return (
                    <Fragment key={session.session_id}>
                    <div
                      key={session.session_id}
                      data-session-menu-root={session.session_id}
                      data-menu-open={openMenu ? "true" : "false"}
                      data-row-part="content"
                      className={`side-row group/session min-h-7 px-1.5 hover:bg-surface-hover focus-within:bg-surface-hover${isCurrent ? " selected" : ""}${
                        openMenu ? " menu-open" : ""
                      }`}
                      role="link"
                      tabIndex={0}
                      data-testid={`session-item-${session.session_id}`}
                      data-session-id={session.session_id}
                      data-status={session.status}
                      data-selected={isCurrent}
                      title={`${badge.label} · ${label}`}
                      onClick={() => {
                        selectSession(session.session_id);
                        onSelect?.();
                      }}
                      onKeyDown={(event) => {
                        if (event.key !== "Enter" && event.key !== " ") return;
                        event.preventDefault();
                        selectSession(session.session_id);
                        onSelect?.();
                      }}
                    >
                      <span data-row-part="content" className="contents min-h-7 px-1.5">
                      <span
                        data-testid={`session-status-${session.session_id}`}
                        data-tone={badge.tone}
                        aria-hidden="true"
                        className={`dot ${TONE_STYLE[badge.tone]}`}
                      />
                      <span
                        data-testid={`session-status-label-${session.session_id}`}
                        className="sr-only"
                      >
                        {badge.label}
                      </span>
                      <span className="s-name">{label}</span>
                      <span
                        data-testid={`session-time-${session.session_id}`}
                        className="s-time group-hover/session:invisible group-focus-within/session:invisible"
                      >
                        {relativeTime(session.created_at, Date.now())}
                      </span>
                      <span className="row-actions">
                        <span
                          data-testid={`session-menu-anchor-${session.session_id}`}
                          className="invisible group-hover/session:visible group-focus-within/session:visible"
                        >
                          <button
                            type="button"
                            className="row-menu"
                            data-testid={`session-menu-${session.session_id}`}
                            title={`「${label}」会话菜单`}
                            aria-label={`「${label}」会话菜单`}
                            aria-haspopup="menu"
                            aria-expanded={openMenu}
                            onClick={(event) => {
                              event.stopPropagation();
                              const anchor = event.currentTarget.getBoundingClientRect();
                              setSessionMenu((current) =>
                                current?.id === session.session_id
                                  ? null
                                  : { id: session.session_id, anchor },
                              );
                            }}
                          >
                            <Icon name="more" size={14} />
                          </button>
                        </span>
                      </span>
                      </span>

                      {openMenu ? (
                        <Popover
                          anchor={sessionMenu.anchor}
                          testId={`session-menu-panel-${session.session_id}`}
                          onClose={() => setSessionMenu(null)}
                        >
                          <button
                            role="menuitem"
                            data-testid={`session-menu-copy-${session.session_id}`}
                            type="button"
                            className="menu-item"
                            onClick={() => copySessionId(session.session_id)}
                          >
                            复制会话 ID
                          </button>
                          <button
                            role="menuitem"
                            data-testid={`session-menu-archive-${session.session_id}`}
                            type="button"
                            className="menu-item"
                            onClick={() => {
                              setSessionMenu(null);
                              toggleArchive(session.session_id);
                            }}
                          >
                            {archivedSet.has(session.session_id) ? "取消归档" : "归档会话"}
                          </button>
                          {session.status === "ended" ? null : (
                            <button
                              role="menuitem"
                              data-testid={`session-menu-close-${session.session_id}`}
                              type="button"
                              className="menu-item text-red-400"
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
                    </div>
                    {kids.map((child) => {
                      const childLabel = child.title || child.session_id;
                      const childCurrent = child.session_id === currentSessionId;
                      return (
                        <button
                          key={child.session_id}
                          type="button"
                          data-testid={`session-item-${child.session_id}`}
                          data-session-id={child.session_id}
                          data-status={child.status}
                          data-subagent="true"
                          data-selected={childCurrent}
                          title={`${child.status} · ${childLabel}`}
                          className={`side-row subagent-row${childCurrent ? " selected" : ""}`}
                          onClick={() => {
                            selectSession(child.session_id);
                            onSelect?.();
                          }}
                        >
                          <span className="dot" aria-hidden="true" />
                          <span className="s-name">{childLabel}</span>
                        </button>
                      );
                    })}
                    </Fragment>
                  );
                })}
              </div>

              {group.total > limit && needle === "" ? (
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
      </div>

      <div className="side-footer">
        <div className="profile-wrap">
          <button
            className="profile"
            type="button"
            data-testid="profile-menu"
            aria-haspopup="menu"
            aria-expanded={profileOpen}
            onClick={(event) => {
              event.stopPropagation();
              setProfileOpen((value) => !value);
            }}
          >
            <span className="avatar">M</span>
            <span className="grow">
              <span className="profile-name">本地环境</span>
              <span className="caption" style={{ display: "block", fontSize: 11 }}>
                仅在此设备运行
              </span>
            </span>
            <span className="icon chev" aria-hidden="true" style={{ width: 12, height: 12 }}>
              <Icon name="chevron" size={12} />
            </span>
          </button>
          {profileOpen ? (
            <div className="profile-popover" role="menu">
              <div className="profile-info">
                <strong>本地环境</strong>
                <span className="profile-path">
                  {settings.defaults.workspace ?? workspaceState.workspaces[0]?.path ?? "—"}
                </span>
                <span className="caption">Sunday · 工作区可写</span>
              </div>
              <div className="menu-sep" />
              <button
                className="menu-item"
                type="button"
                role="menuitem"
                data-testid="settings-open"
                onClick={() => {
                  setSettingsOpen(true);
                }}
              >
                <Icon name="gear" size={14} />
                <span className="grow">设置</span>
              </button>
              <button
                className="menu-item"
                type="button"
                role="menuitem"
                data-testid="feedback-open"
                onClick={openFeedback}
              >
                <Icon name="source" size={14} />
                <span className="grow">意见反馈</span>
              </button>
              <button
                className="menu-item"
                type="button"
                role="menuitem"
                data-testid="about-open"
                onClick={() => {
                  setProfileOpen(false);
                  setAboutOpen(true);
                }}
              >
                <Icon name="check" size={14} />
                <span className="grow">关于 Sunday</span>
              </button>
            </div>
          ) : null}
        </div>
        <div className="disclaimer">内容由 AI 生成，请核实重要信息 · Sunday</div>
      </div>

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
          cardClassName="settings-dialog"
          flush
          onClose={() => setSettingsOpen(false)}
        >
          <SettingsPanel />
        </Dialog>
      ) : null}
      {aboutOpen ? (
        <Dialog labelId="about-title" testId="about-dialog" onClose={() => setAboutOpen(false)}>
          <h2 id="about-title" className="text-sm font-medium text-fg">
            关于 Sunday
          </h2>
          <p className="mt-2 text-xs text-fg-secondary">
            Sunday 是本地实验版 agent harness：会话、日志与文件都保留在本机；
            模型服务与审批在输入区切换。
          </p>
          <UpdatePanel />
        </Dialog>
      ) : null}
    </aside>
  );
}
