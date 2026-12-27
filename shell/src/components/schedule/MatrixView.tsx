import { Fragment } from "react";
import { addDays, formatScheduleCN, inScheduleScope, isReview, projectColor, scheduleDate, scheduleEndDate, type ScheduleItem } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";

const DOW = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
const itemClass = (item: ScheduleItem) => isReview(item) ? "border border-orange-400/60 bg-orange-900/20 text-orange-100" : item.kind === "milestone" ? "bg-amber-800/50 text-amber-50" : item.kind === "task" ? "bg-sky-900/60 text-sky-50" : "bg-neutral-700/60 text-fg";

export default function MatrixView() {
  const { today, rangeStart, projects, items, scope, selectedId, selectItem } = useScheduleStore();
  const start = rangeStart || today;
  const days = start === "" ? [] : Array.from({ length: 28 }, (_, i) => addDays(start, i));
  return (
    <div data-testid="schedule-matrix" className="min-h-0 flex-1 overflow-auto">
      <div className="grid" style={{ gridTemplateColumns: "128px repeat(28, minmax(86px, 1fr))", minWidth: 2528 }}>
        <div className="sticky left-0 top-0 z-10 flex items-center border-b border-line bg-surface-raised px-2 py-2 text-11 text-fg-secondary">{start === "" ? "" : `${Number(start.slice(5, 7))}/${Number(start.slice(8))}起`}</div>
        {days.map((day) => <div key={day} data-testid={`matrix-day-${day}`} className={`sticky top-0 z-10 border-b border-l border-line px-1 py-1.5 text-11 ${day === today ? "bg-surface-hover font-semibold text-fg" : "bg-surface-raised text-fg-secondary"}`}><div>{day.slice(5).replace("-", "/")}</div><div className="text-10 opacity-60">{DOW[(new Date(`${day}T00:00:00`).getDay() + 6) % 7]}{day === today ? "·今" : ""}</div></div>)}
        {projects.map((project) => {
          const lane = items.filter((item) => inScheduleScope(item, scope) && item.projectId === project.id && scheduleDate(item) !== null);
          return (
            <Fragment key={project.id}>
              <div data-testid={`matrix-lane-${project.id}`} className="sticky left-0 z-10 flex items-start border-b border-line bg-surface-raised px-3 py-3 text-xs font-semibold" style={{ borderLeft: `3px solid ${projectColor(project)}` }}>{project.title}</div>
              {days.map((day) => {
                const cell = lane.filter((item) => { const from = scheduleDate(item) ?? ""; const to = scheduleEndDate(item) || from; return from <= day && day <= to && !(item.kind === "milestone" && from !== day); });
                return (
                  <div key={`${project.id}-${day}`} data-testid={`matrix-cell-${project.id}-${day}`} className={`flex min-h-[106px] flex-col gap-1 border-b border-l border-line p-1 ${day === today ? "bg-surface-hover/40" : ""}`}>
                    {cell.map((item) => { const review = isReview(item); return (
                      <button key={item.id} type="button" data-testid={`schedule-item-${item.id}`} data-kind={review ? "review" : item.kind} data-selected={selectedId === item.id} title={`${item.title}（${formatScheduleCN(scheduleDate(item))}）`} onClick={() => selectItem(item.id)} className={`flex w-full min-w-0 items-center gap-1 rounded-md px-1.5 py-1 text-left text-11 leading-tight ${itemClass(item)} ${selectedId === item.id ? "ring-2 ring-sky-400" : ""}`}><span className="text-10">{item.kind === "milestone" ? "○" : review ? "✦" : "●"}</span><span className="truncate">{review ? `验收 · ${item.title}` : item.title}</span></button>
                    ); })}
                  </div>
                );
              })}
            </Fragment>
          );
        })}
      </div>
    </div>
  );
}
