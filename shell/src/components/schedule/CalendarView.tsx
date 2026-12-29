import { useState } from "react";
import { addDays, formatScheduleCN, inScheduleScope, minutesOf, scheduleDate, scheduleEndDate, weekStartOf } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
import GanttView from "./GanttView";
import ScheduleChip from "./ScheduleChip";
const DOW = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
const NAV = "h-7 rounded-md border border-line px-2 text-11 text-fg-muted hover:bg-surface-hover";
export default function CalendarView() {
  const { today, calMode, items, scope } = useScheduleStore();
  const [offset, setOffset] = useState(0);
  if (calMode === "timeline") return <div data-testid="schedule-calendar-timeline" className="flex min-h-0 flex-1 flex-col"><GanttView /></div>;
  const base = today || new Date().toISOString().slice(0, 10);
  const dayItems = (day: string) => items.filter((item) => inScheduleScope(item, scope) && scheduleDate(item) !== null && (scheduleDate(item) ?? "") <= day && day <= (scheduleEndDate(item) || scheduleDate(item) || ""));
  if (calMode === "week") {
    const days = Array.from({ length: 7 }, (_, i) => addDays(weekStartOf(base), offset * 7 + i));
    const hours = Array.from({ length: 18 }, (_, i) => i + 6), px = 34, H = hours.length * px;
    return (
      <div data-testid="schedule-calendar-week" className="flex min-h-0 flex-1 flex-col">
        <div className="flex h-11 flex-none items-center gap-2 border-b border-line px-3.5 text-13 font-semibold"><button type="button" className={NAV} title="上一周" onClick={() => setOffset(offset - 1)}>‹</button><span>本周 · {formatScheduleCN(days[0])} – {formatScheduleCN(days[6])}</span><button type="button" className={NAV} title="下一周" onClick={() => setOffset(offset + 1)}>›</button><button type="button" className={NAV} onClick={() => setOffset(0)}>今天</button></div>
        <div className="min-h-0 flex-1 overflow-auto">
          <div className="sticky top-0 z-10 grid bg-surface-raised" style={{ gridTemplateColumns: "48px repeat(7,minmax(0,1fr))" }}><div className="h-8 border-b border-line" />{DOW.map((d, i) => <div key={d} className={`flex h-8 items-center border-b border-l border-line px-2 text-11 ${days[i] === base ? "font-semibold text-fg" : "text-fg-muted"}`}>{d} {Number(days[i]?.slice(8))}</div>)}</div>
          <div className="grid" style={{ gridTemplateColumns: "48px repeat(7,minmax(0,1fr))" }}>
            <div>{hours.map((h) => <div key={h} className="text-right text-10 text-fg-muted" style={{ height: px, paddingRight: 5, transform: "translateY(-6px)" }}>{String(h).padStart(2, "0")}:00</div>)}</div>
            {days.map((day) => <div key={day} data-testid={`calendar-day-${day}`} className="relative border-l border-line" style={{ height: H, background: day === base ? "rgba(145,167,242,.05)" : undefined }}>
              {hours.map((h) => <div key={h} className="border-b border-line/40" style={{ height: px }} />)}
              {dayItems(day).map((item) => { const top = Math.max(0, (((minutesOf(item.startsAt) ?? 360) - 360) / 60) * px), h = Math.max(22, ((item.estimatedMinutes || 30) / 60) * px); return <div key={item.id} className="absolute left-0.5 right-0.5" style={{ top, height: Math.min(h, H - top - 2) }}><ScheduleChip item={item} className="h-full items-start overflow-hidden" /></div>; })}
            </div>)}
          </div>
        </div>
      </div>
    );
  }
  const cursor = new Date(`${base}T00:00:00`); cursor.setDate(1); cursor.setMonth(cursor.getMonth() + offset);
  const y = cursor.getFullYear(), m = cursor.getMonth(), first = `${y}-${String(m + 1).padStart(2, "0")}-01`;
  const cells = Array.from({ length: 42 }, (_, i) => addDays(first, i - ((new Date(y, m, 1).getDay() + 6) % 7)));
  return (
    <div data-testid="schedule-calendar-month" className="flex min-h-0 flex-1 flex-col">
      <div className="flex h-11 flex-none items-center gap-2 border-b border-line px-3.5 text-13 font-semibold"><button type="button" className={NAV} title="上一月" onClick={() => setOffset(offset - 1)}>‹</button><span>{y}年{m + 1}月</span><button type="button" className={NAV} title="下一月" onClick={() => setOffset(offset + 1)}>›</button><button type="button" className={NAV} onClick={() => setOffset(0)}>今天</button></div>
      <div className="min-h-0 flex-1 overflow-auto"><div className="grid min-h-full grid-cols-7">
        {DOW.map((d) => <div key={d} className="border-b border-line px-2.5 py-2 text-11 font-normal text-fg-muted">{d}</div>)}
        {cells.map((day) => <div key={day} data-testid={`calendar-day-${day}`} className={`flex min-h-[72px] min-w-0 flex-col gap-1 border-b border-r border-line p-1 ${day === base ? "bg-surface-hover/60" : ""} ${Number(day.slice(5, 7)) === m + 1 ? "" : "opacity-45"}`}>
          <div className={`text-11 ${day === base ? "font-semibold text-fg" : "text-fg-muted"}`}>{Number(day.slice(8))}</div>
          {dayItems(day).slice(0, 4).map((item) => <ScheduleChip key={item.id} item={item} />)}
        </div>)}
      </div></div>
    </div>
  );
}
