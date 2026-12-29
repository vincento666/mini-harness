import { useState } from "react";
import { useAppStore } from "../../stores/app";
import IconButton from "../IconButton";

const SUGGESTIONS = ["看看我今天有什么安排", "帮我把待验收任务排进日历", "新建明天下午3点的复盘会，45分钟"];

interface Props {
  sidebarCollapsed?: boolean;
  onExpandSidebar?: () => void;
}

export default function ScheduleMain({ sidebarCollapsed = false, onExpandSidebar }: Props) {
  const railOpen = useAppStore((state) => state.rightRailOpen);
  const toggleRail = useAppStore((state) => state.toggleRightRail);
  const [draft, setDraft] = useState("");
  return (
    <div data-testid="schedule-main" className="flex min-h-0 flex-1 flex-col">
      <header data-testid="schedule-assistant-header" className="flex h-[52px] flex-none items-center gap-3 border-b border-line px-5">
        {sidebarCollapsed && onExpandSidebar !== undefined ? (
          <IconButton testId="sidebar-expand" label="展开侧栏" icon="panel-left" className="sidebar-expand-btn" onClick={onExpandSidebar} />
        ) : null}
        <span className="text-sm font-semibold text-fg">日程助手</span>
        <div className="ml-auto flex items-center gap-2"><IconButton testId="schedule-rail-toggle" label={railOpen ? "收起右侧窗口" : "在右侧打开日程窗口"} icon="panel-right" expanded={railOpen} onClick={() => toggleRail()} /></div>
      </header>
      <div className="canvas" data-testid="schedule-chat"><div className="canvas-inner pt-6">
        <div className="msg-row assistant"><div className="msg-body"><p className="text-13 leading-6 text-fg-secondary">告诉我安排就行，改完右侧日程窗口同步更新。</p></div></div>
        <div className="mt-2 flex flex-wrap gap-1.5">{SUGGESTIONS.map((text) => <button key={text} type="button" data-testid="schedule-suggestion" className="rounded-lg border border-line-strong bg-surface-raised px-2.5 py-1 text-11 text-fg-secondary hover:text-fg" onClick={() => setDraft(text)}>{text}</button>)}</div>
      </div></div>
      <div className="composer-dock"><div className="composer-inner"><div className="composer-card gap-2 p-2">
        <textarea data-testid="schedule-composer" className="composer-input min-h-9" rows={2} value={draft} placeholder="例如：新建明天下午3点的评审会；把复盘改到周六上午；帮我把待验收排进日历…" aria-label="给日程助手发消息" onChange={(event) => setDraft(event.target.value)} />
      </div></div></div>
    </div>
  );
}
