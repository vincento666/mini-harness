import { useEffect, useRef, useState } from "react";
import { addDays, formatScheduleCN, inScheduleScope, isReview, minutesOf, projectColor, scheduleDate, scheduleEndDate, weekStartOf, type ScheduleItem } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
const DOW = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
const TIERS = [["1h", "1小时", 60], ["30min", "30分钟", 30], ["15min", "15分钟", 15]] as const;
const NAV = "h-6 rounded-md border border-line px-1.5 text-11 text-fg-muted hover:bg-surface-hover";
export default function GanttView() {
  const { today, items, projects, scope, selectedId, selectItem } = useScheduleStore();
  const [offset, setOffset] = useState(0), [tier, setTier] = useState<"1h" | "30min" | "15min">("30min");
  const scrollRef = useRef<HTMLDivElement>(null);
  const base = today || new Date().toISOString().slice(0, 10);
  const days = Array.from({ length: 7 }, (_, i) => addDays(weekStartOf(base), offset * 7 + i));
  const w0 = days[0] ?? base, w6 = days[6] ?? base, pxPerMin = 480 / (TIERS.find((entry) => entry[0] === tier)?.[2] ?? 30) / 60, dayW = 1440 * pxPerMin, w0Ms = new Date(`${w0}T00:00:00`).getTime();
  useEffect(() => { if (scrollRef.current) scrollRef.current.scrollLeft = Math.max(0, 230 + Math.max(0, days.indexOf(base)) * dayW - 100); }, [offset, base, tier]);
  const rows = items.filter((item) => inScheduleScope(item, scope) && scheduleDate(item) !== null && (scheduleDate(item) ?? "") <= w6 && (scheduleEndDate(item) || scheduleDate(item) || "") >= w0).sort((a, b) => `${scheduleDate(a)}|${a.startsAt ?? ""}|${a.id}`.localeCompare(`${scheduleDate(b)}|${b.startsAt ?? ""}|${b.id}`));
  const colorOf = (item: ScheduleItem) => item.kind === "milestone" ? "#d9a441" : isReview(item) ? "#d38cf5" : item.projectId === "personal" ? "#b28cf2" : projectColor(projects.find((p) => p.id === item.projectId));
  const barOf = (item: ScheduleItem) => {
    const date = scheduleDate(item) ?? w0, sd = Math.round((new Date(`${date}T00:00:00`).getTime() - w0Ms) / 86400000), ed = Math.round((new Date(`${scheduleEndDate(item) || date}T00:00:00`).getTime() - w0Ms) / 86400000), timed = minutesOf(item.startsAt) !== null;
    const start = sd * 1440 + (timed ? (minutesOf(item.startsAt) ?? 0) : 0), end = timed ? (ed > sd ? ed * 1440 + 1080 : start + Math.max(15, item.estimatedMinutes || 30)) : (ed + 1) * 1440;
    const left = Math.max(0, Math.min(start, 10080)), right = Math.max(0, Math.min(end, 10080));
    return { left: left * pxPerMin, width: Math.max(24, (right - left) * pxPerMin) };
  };
  return (
    <div data-testid="schedule-gantt" className="flex min-h-0 flex-1 flex-col">
      <div className="flex h-10 flex-none items-center justify-between gap-2 border-b border-line px-3.5">
        <div className="flex items-center gap-1"><button type="button" className={NAV} title="上周" onClick={() => setOffset(offset - 1)}>‹</button><span className="text-11 font-medium">{formatScheduleCN(w0)} – {formatScheduleCN(w6)}</span><button type="button" className={NAV} title="下周" onClick={() => setOffset(offset + 1)}>›</button><button type="button" className={NAV} onClick={() => setOffset(0)}>本周</button></div>
        <div className="flex items-center gap-0.5 rounded-lg bg-surface-raised p-0.5" title="时间刻度">{TIERS.map(([value, label]) => <button key={value} type="button" data-testid={`gantt-tier-${value}`} aria-pressed={tier === value} className={`h-5 rounded px-1.5 text-11 ${tier === value ? "bg-surface-hover text-fg" : "text-fg-muted"}`} onClick={() => setTier(value)}>{label}</button>)}</div>
      </div>
      <div ref={scrollRef} className="min-h-0 flex-1 overflow-auto"><div style={{ minWidth: 230 + dayW * 7 }}>
        <div className="flex border-b border-line"><div className="sticky left-0 z-10 w-[230px] flex-none bg-surface-raised px-2.5 py-2 text-11 text-fg-muted">事项（{rows.length}）</div>{days.map((d, i) => <div key={d} className={`h-8 flex-none border-l border-line text-11 ${d === base ? "bg-surface-hover font-semibold text-fg" : "text-fg-muted"}`} style={{ width: dayW, lineHeight: "32px", paddingLeft: 6 }}>{DOW[i]} {d.slice(5).replace("-", "/")}</div>)}</div>
        {rows.length === 0 ? <div className="p-7 text-center text-xs text-fg-muted">本周（{formatScheduleCN(w0)} – {formatScheduleCN(w6)}）没有已排期的任务，点「‹ ›」切换周或「本周」回到今天所在周</div> : rows.map((item) => {
          const bar = barOf(item), color = colorOf(item);
          return <div key={item.id} className="flex border-b border-line" data-testid={`gantt-row-${item.id}`}>
            <div className="sticky left-0 z-10 flex w-[230px] flex-none items-center gap-1.5 border-r border-line bg-surface-raised px-2.5 py-2"><span className="h-1.5 w-1.5 flex-none rounded-full" style={{ background: color }} /><button type="button" className="truncate text-left text-11 hover:underline" onClick={() => selectItem(item.id)}>{item.title}</button></div>
            <div className="relative h-10 flex-none" style={{ width: dayW * 7 }}>
              {days.map((d, i) => <div key={d} className={`absolute inset-y-0 border-l border-line/40 ${d === base ? "bg-surface-hover/40" : ""}`} style={{ left: i * dayW, width: dayW }} />)}
              <button type="button" data-testid={`gantt-bar-${item.id}`} data-selected={selectedId === item.id} title={`${item.title} · ${formatScheduleCN(scheduleDate(item))} ${item.startsAt || "全天"} · 预估${item.estimatedMinutes ?? 0}m`} onClick={() => selectItem(item.id)} className={`absolute top-2 h-6 overflow-hidden rounded-md border px-1.5 text-left text-10 text-fg ${selectedId === item.id ? "ring-2 ring-sky-400" : ""}`} style={{ left: bar.left, width: bar.width, background: `${color}2e`, borderColor: `${color}88` }}>{item.title}</button>
            </div>
          </div>;
        })}
      </div></div>
    </div>
  );
}
