import { useEffect } from "react";
import { useScheduleStore } from "../../stores/schedule";
import Inspector from "./Inspector";
import MatrixView from "./MatrixView";
import TableView from "./TableView";

const VIEWS = [["matrix", "矩阵"], ["table", "表格"]] as const;
const SCOPES = [["mine", "个人", "个人日程"], ["team", "团队", "Agent Team 项目与团队日程"], ["all", "全部", "个人与团队全部日程"]] as const;

export default function SchedulePane() {
  const view = useScheduleStore((state) => state.view);
  const scope = useScheduleStore((state) => state.scope);
  const selectedId = useScheduleStore((state) => state.selectedId);
  const items = useScheduleStore((state) => state.items);
  const error = useScheduleStore((state) => state.error);
  const setView = useScheduleStore((state) => state.setView);
  const setScope = useScheduleStore((state) => state.setScope);
  const selectItem = useScheduleStore((state) => state.selectItem);
  useEffect(() => { void useScheduleStore.getState().connect(); }, []);
  const selected = selectedId === null ? null : (items.find((item) => item.id === selectedId) ?? null);
  return (
    <div data-testid="schedule-pane" className="relative flex min-h-0 flex-1 flex-col overflow-hidden bg-surface text-fg">
      <div className="flex flex-none flex-wrap items-center gap-1.5 border-b border-line px-2 py-1.5">
        <div role="tablist" aria-label="视图切换" className="flex items-center gap-1">{VIEWS.map(([value, label]) => <button key={value} type="button" role="tab" aria-selected={view === value} data-testid={`schedule-view-${value}`} className={`h-7 rounded-lg px-2 text-xs ${view === value ? "bg-surface-hover font-medium text-fg" : "text-fg-muted hover:bg-surface-hover"}`} onClick={() => setView(value)}>{label}</button>)}</div>
        <div className="ml-auto flex items-center gap-0.5 rounded-lg bg-surface-raised p-0.5" title="切换日程范围：个人 / 团队 / 全部">{SCOPES.map(([value, label, title]) => <button key={value} type="button" data-testid={`schedule-scope-${value}`} title={title} aria-pressed={scope === value} className={`h-5 rounded px-1.5 text-11 ${scope === value ? "bg-surface-hover text-fg" : "text-fg-muted"}`} onClick={() => setScope(value)}>{label}</button>)}</div>
      </div>
      {error === null ? null : <p data-testid="schedule-error" className="px-2 py-1 text-xs text-red-400">{error}</p>}
      <div className="flex min-h-0 flex-1 flex-col">{view === "matrix" ? <MatrixView /> : <TableView />}</div>
      {selected === null ? null : <Inspector item={selected} onClose={() => selectItem(null)} />}
    </div>
  );
}
