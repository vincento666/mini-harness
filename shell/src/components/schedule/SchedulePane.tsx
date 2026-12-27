import { useEffect } from "react";
import { inScheduleScope } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
import BoardView from "./BoardView";
import CalendarView from "./CalendarView";
import GanttView from "./GanttView";
import Inbox from "./Inbox";
import Inspector from "./Inspector";
import MatrixView from "./MatrixView";
import TableView from "./TableView";

const VIEWS = [["matrix", "矩阵"], ["calendar", "日历"], ["gantt", "甘特"], ["table", "表格"], ["board", "看板"]] as const;
const CAL_MODES = [["month", "月"], ["week", "周"], ["timeline", "时间线"]] as const;
const SCOPES = [["mine", "个人", "个人日程"], ["team", "团队", "Agent Team 项目与团队日程"], ["all", "全部", "个人与团队全部日程"]] as const;

export default function SchedulePane() {
  const { view, calMode, scope, selectedId, items, undoStack, inboxOpen, error, setView, setCalMode, setScope, selectItem, toggleInbox, undo } = useScheduleStore();
  useEffect(() => { void useScheduleStore.getState().connect(); }, []);
  const selected = selectedId === null ? null : (items.find((item) => item.id === selectedId) ?? null);
  const inboxCount = items.filter((item) => inScheduleScope(item, scope) && !item.plainDate && item.kind !== "milestone").length;
  return (
    <div data-testid="schedule-pane" className="relative flex min-h-0 flex-1 flex-col overflow-hidden bg-surface text-fg">
      <div className="flex flex-none flex-wrap items-center gap-1.5 border-b border-line px-2 py-1.5">
        <div role="tablist" aria-label="视图切换" className="flex items-center gap-1">{VIEWS.map(([value, label]) => <button key={value} type="button" role="tab" aria-selected={view === value} data-testid={`schedule-view-${value}`} className={`h-7 rounded-lg px-2 text-xs ${view === value ? "bg-surface-hover font-medium text-fg" : "text-fg-muted hover:bg-surface-hover"}`} onClick={() => setView(value)}>{label}</button>)}</div>
        {view === "calendar" ? <div role="tablist" aria-label="日历模式" className="flex items-center gap-0.5 border-l border-line pl-1.5">{CAL_MODES.map(([value, label]) => <button key={value} type="button" role="tab" aria-selected={calMode === value} data-testid={`schedule-cal-${value}`} className={`h-6 rounded px-1.5 text-11 ${calMode === value ? "bg-surface-hover font-medium text-fg" : "text-fg-muted hover:bg-surface-hover"}`} onClick={() => setCalMode(value)}>{label}</button>)}</div> : null}
        <div className="ml-auto flex items-center gap-1">
          <div className="flex items-center gap-0.5 rounded-lg bg-surface-raised p-0.5" title="切换日程范围：个人 / 团队 / 全部">{SCOPES.map(([value, label, title]) => <button key={value} type="button" data-testid={`schedule-scope-${value}`} title={title} aria-pressed={scope === value} className={`h-5 rounded px-1.5 text-11 ${scope === value ? "bg-surface-hover text-fg" : "text-fg-muted"}`} onClick={() => setScope(value)}>{label}</button>)}</div>
          <button type="button" data-testid="schedule-inbox" title="打开收件箱" aria-expanded={inboxOpen} className="h-6 rounded px-1.5 text-11 text-fg-muted hover:bg-surface-hover" onClick={toggleInbox}>收件箱{inboxCount > 0 ? `(${inboxCount})` : ""}</button>
          <button type="button" data-testid="schedule-undo" title="撤销上一步日程修改" aria-label="撤销" disabled={undoStack.length === 0} className="h-6 rounded px-1.5 text-11 text-fg-muted hover:bg-surface-hover disabled:opacity-40" onClick={() => void undo()}>↶</button>
        </div>
      </div>
      {error === null ? null : <p data-testid="schedule-error" className="px-2 py-1 text-xs text-red-400">{error}</p>}
      <div className="flex min-h-0 flex-1 flex-col">{view === "matrix" ? <MatrixView /> : view === "calendar" ? <CalendarView /> : view === "gantt" ? <GanttView /> : view === "table" ? <TableView /> : <BoardView />}</div>
      {inboxOpen ? <Inbox onClose={toggleInbox} /> : null}
      {selected === null ? null : <Inspector item={selected} onClose={() => selectItem(null)} />}
    </div>
  );
}
