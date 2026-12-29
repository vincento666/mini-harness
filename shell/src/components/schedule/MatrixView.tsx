import { Fragment, useEffect, useState } from "react";
import { addDays, inScheduleScope, projectColor, scheduleDate, scheduleEndDate, weekStartOf } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
import ScheduleChip from "./ScheduleChip";

const DOW = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];

export default function MatrixView() {
  const { today, rangeStart, projects, items, scope } = useScheduleStore();
  const base = rangeStart || today;
  const [start, setStart] = useState(base);
  useEffect(() => { setStart(base); }, [base]);
  const todayWeek = today === "" ? base : weekStartOf(today);
  const days = start === "" ? [] : Array.from({ length: 28 }, (_, i) => addDays(start, i));
  return (
    <div data-testid="schedule-matrix" className="min-h-0 flex-1 overflow-auto">
      <div className="grid" style={{ gridTemplateColumns: "128px repeat(28, minmax(86px, 1fr))", minWidth: 2528 }}>
        <div className="sticky left-0 top-0 z-10 flex items-center gap-1 border-b border-line bg-surface-raised px-2 py-2 text-11 text-fg-secondary">
          <button type="button" data-testid="matrix-prev" title="前移一周" aria-label="前移一周" disabled={start === ""} className="rounded px-1 hover:bg-surface-hover disabled:opacity-40" onClick={() => setStart(addDays(start, -7))}>‹</button>
          <span>{start === "" ? "" : `${Number(start.slice(5, 7))}/${Number(start.slice(8))}起`}</span>
          <button type="button" data-testid="matrix-next" title="后移一周" aria-label="后移一周" disabled={start === ""} className="rounded px-1 hover:bg-surface-hover disabled:opacity-40" onClick={() => setStart(addDays(start, 7))}>›</button>
          <button type="button" data-testid="matrix-today" title="回到本周" className="ml-auto text-10 opacity-75 hover:opacity-100" onClick={() => setStart(todayWeek)}>今天</button>
        </div>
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
                    {cell.map((item) => <ScheduleChip key={item.id} item={item} />)}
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
