import type { CanvasTab } from "../stores/app";
import { useAppStore } from "../stores/app";
import Icon from "./icons";
import SessionHeader from "./SessionHeader";

const TABS: ReadonlyArray<{ tab: CanvasTab; label: string; testId: string }> = [
  { tab: "conversation", label: "对话", testId: "view-conversation" },
  { tab: "events", label: "事件", testId: "view-events" },
  { tab: "trajectory", label: "轨迹", testId: "view-trajectory" },
];

/**
 * 主会话区标题栏（在画布滚动区之外）：标题与三个页签左对齐置顶，右栏开关在最右、
 * 与标题同一竖直高度；底边一条发丝线与正文分界。
 */
interface Props {
  sidebarCollapsed?: boolean;
  onExpandSidebar?: () => void;
}

export default function SessionTopBar({ sidebarCollapsed = false, onExpandSidebar }: Props) {
  const sessionId = useAppStore((state) => state.currentSessionId);
  const sessions = useAppStore((state) => state.sessions);
  const records = useAppStore((state) => state.projection.records);
  const decidedApprovals = useAppStore((state) => state.decidedApprovals);
  const tab = useAppStore((state) => state.canvasTab);
  const setTab = useAppStore((state) => state.setCanvasTab);
  const railOpen = useAppStore((state) => state.rightRailOpen);
  const toggleRail = useAppStore((state) => state.toggleRightRail);

  const session = sessions.find((item) => item.session_id === sessionId) ?? null;
  const teamFields = session as (typeof session & { team?: boolean; member_of?: string | null }) | null;
  const team = teamFields?.team === true;
  const member = typeof teamFields?.member_of === "string" && teamFields.member_of !== "";

  return (
    <header
      data-testid="session-topbar"
      className={`session-topbar${sidebarCollapsed ? " has-sidebar-expand" : ""}`}
    >
      {sidebarCollapsed && onExpandSidebar !== undefined ? (
        <button type="button" data-testid="sidebar-expand" aria-label="展开侧栏" title="展开侧栏" className="icon-btn sidebar-expand-btn" onClick={onExpandSidebar}><Icon name="panel-left" /></button>
      ) : null}
      <SessionHeader
        session={session}
        records={records}
        decidedApprovals={decidedApprovals}
        team={team}
        member={member}
      />
      <div role="tablist" aria-label="会话视图" className="canvas-tabs">
        {TABS.map((item) => (
          <button
            key={item.tab}
            data-testid={item.testId}
            data-active={tab === item.tab}
            type="button"
            role="tab"
            aria-selected={tab === item.tab}
            className={`segment${tab === item.tab ? " active" : ""}`}
            onClick={() => setTab(item.tab)}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div className="session-topbar-right">
        <button
          type="button"
          data-testid="session-brief-open"
          aria-label="会话概览"
          aria-haspopup="dialog"
          title="会话概览：环境、团队任务与成员"
          className="icon-btn session-brief-toggle"
        >
          <Icon name="list" />
        </button>
        <button
          type="button"
          data-testid="right-rail-toggle"
          aria-label={railOpen ? "收起右栏" : "展开右栏"}
          aria-expanded={railOpen}
          title={railOpen ? "收起右栏" : "展开文件与工具"}
          className="icon-btn session-rail-toggle"
          onClick={() => toggleRail()}
        >
          <Icon name="panel-right" />
        </button>
      </div>
    </header>
  );
}
