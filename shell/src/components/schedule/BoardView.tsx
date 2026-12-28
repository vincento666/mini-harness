import { formatScheduleCN, inScheduleScope, isReview, type ScheduleStage } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
export default function BoardView() {
  const { items, stages, scope, selectedId, selectItem } = useScheduleStore();
  const columns: Array<{ id: string | null; title: string }> = [...stages.map((stage: ScheduleStage) => ({ id: stage.id, title: stage.title ?? stage.name ?? stage.id })), { id: null, title: "未归类" }];
  const visible = items.filter((item) => inScheduleScope(item, scope) && item.kind !== "milestone");
  return (
    <div data-testid="schedule-board" className="min-h-0 flex-1 overflow-auto p-2.5"><div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${columns.length}, minmax(160px, 1fr))` }}>
      {columns.map((column) => {
        const list = visible.filter((item) => (column.id === null ? !item.stageId : item.stageId === column.id));
        return <div key={column.id ?? "none"} data-testid={`board-col-${column.id ?? "none"}`} className="flex min-h-[120px] flex-col rounded-lg border border-line bg-surface-raised p-1.5">
          <div className="flex items-center justify-between px-1 py-1 text-11 font-semibold text-fg-secondary"><span>{column.title}</span><span className="font-normal text-fg-muted">{list.length} 项</span></div>
          <div className="flex flex-col gap-1.5">{list.map((item) => <button key={item.id} type="button" data-testid={`board-card-${item.id}`} data-selected={selectedId === item.id} onClick={() => selectItem(item.id)} className={`rounded-lg border border-line bg-surface p-2 text-left ${selectedId === item.id ? "ring-2 ring-sky-400" : ""} ${item.status === "done" ? "opacity-60" : ""}`}><div className="truncate text-xs font-medium text-fg">{isReview(item) ? "✦ " : ""}{item.title}</div><div className="mt-1 text-10 text-fg-muted">阶段 {column.title}<br />截止日 {item.plainDate ? formatScheduleCN(item.plainDate) : "无"}<br />估算-实际 {item.estimatedMinutes || "无"} / {item.actualMinutes || "无"}</div></button>)}</div>
        </div>;
      })}
    </div></div>
  );
}
