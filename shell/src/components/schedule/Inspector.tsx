import { useEffect, useState } from "react";
import { addMinutes, KIND_LABEL, STATUS_LABEL, type ScheduleItem, type ScheduleItemPatch } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
import Icon from "../icons";

const FIELD = "h-8 w-full rounded-md border border-line bg-surface px-2 text-xs text-fg";

export default function Inspector({ item, onClose }: { item: ScheduleItem; onClose: () => void }) {
  const projects = useScheduleStore((state) => state.projects);
  const activeTimer = useScheduleStore((state) => state.activeTimer);
  const writeItem = useScheduleStore((state) => state.writeItem);
  const timer = useScheduleStore((state) => state.timer);
  const inboxOpen = useScheduleStore((state) => state.inboxOpen);
  const toggleInbox = useScheduleStore((state) => state.toggleInbox);
  const [title, setTitle] = useState(item.title);
  const estimateText = item.estimatedMinutes === undefined || item.estimatedMinutes === null ? "" : String(item.estimatedMinutes);
  const [estimate, setEstimate] = useState(estimateText);
  useEffect(() => { setTitle(item.title); setEstimate(estimateText); }, [item.id, item.version, item.title, estimateText]);
  const commit = (patch: ScheduleItemPatch) => { void writeItem(item.id, patch); };
  const commitTitle = () => { const value = title.trim(); if (value === "" || value === item.title) { setTitle(item.title); return; } commit({ title: value }); };
  const commitEstimate = () => { if (estimate === "") { if (estimateText !== "") commit({ estimatedMinutes: null }); return; } const value = Number(estimate); if (!Number.isInteger(value) || value < 0) { setEstimate(estimateText); return; } if (value !== item.estimatedMinutes) commit({ estimatedMinutes: value }); };
  const commitKind = (kind: ScheduleItem["kind"]) => { if (kind === item.kind) return; const patch: ScheduleItemPatch = { kind }; if (item.kind === "time_block" && kind !== "time_block" && item.startsAt) { patch.startsAt = null; patch.endsAt = null; } if (kind === "time_block" && item.endsDate) patch.endsDate = null; commit(patch); };
  const commitDate = (value: string) => { if (value === (item.plainDate ?? "")) return; if (value === "") commit({ plainDate: null, endsDate: null, startsAt: null, endsAt: null }); else commit({ plainDate: value }); };
  const commitTime = (value: string) => { if (value === (item.startsAt ?? "")) return; if (value === "") commit({ startsAt: null, endsAt: null }); else commit({ startsAt: value, endsAt: addMinutes(value, item.estimatedMinutes || 60) }); };
  const fillBlock = () => { if (item.kind !== "time_block") return; const startsAt = item.startsAt || "09:00"; commit({ startsAt, endsAt: addMinutes(startsAt, item.estimatedMinutes || 60) }); };
  const toInbox = () => { commit({ plainDate: null, endsDate: null, startsAt: null, endsAt: null }); if (!inboxOpen) toggleInbox(); };
  const timerOn = activeTimer !== null && activeTimer.itemId === item.id;
  return (
    <div data-testid="schedule-inspector" className="absolute bottom-2.5 right-2.5 z-20 max-h-[80%] w-[306px] max-w-[calc(100%-20px)] overflow-auto rounded-xl border border-line-strong bg-surface-raised p-3 shadow-float">
      <div className="flex h-9 items-center text-sm font-semibold text-fg">检查器<button type="button" data-testid="inspector-close" aria-label="收起检查器" title="收起检查器" className="ml-auto inline-flex h-6 w-6 items-center justify-center rounded text-fg-muted hover:bg-surface-hover" onClick={onClose}><Icon name="close" size={14} /></button></div>
      <label className="mt-2 block text-11 text-fg-muted">标题<input data-testid="inspector-title" className={FIELD} value={title} onChange={(event) => setTitle(event.target.value)} onBlur={commitTitle} onKeyDown={(event) => { if (event.key === "Enter") commitTitle(); }} /></label>
      <div className="grid grid-cols-2 gap-2">
        <label className="mt-2 block text-11 text-fg-muted">类型<select data-testid="inspector-kind" className={FIELD} value={item.kind} onChange={(event) => commitKind(event.target.value as ScheduleItem["kind"])}>{(["milestone", "task", "time_block"] as const).map((kind) => <option key={kind} value={kind}>{KIND_LABEL[kind]}</option>)}</select></label>
        <label className="mt-2 block text-11 text-fg-muted">状态<select data-testid="inspector-status" className={FIELD} value={item.status} onChange={(event) => commit({ status: event.target.value as ScheduleItem["status"] })}>{(Object.keys(STATUS_LABEL) as ScheduleItem["status"][]).map((status) => <option key={status} value={status}>{STATUS_LABEL[status]}</option>)}</select></label>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <label className="mt-2 block text-11 text-fg-muted">日期<input data-testid="inspector-date" type="date" className={FIELD} value={item.plainDate ?? ""} onChange={(event) => commitDate(event.target.value)} /></label>
        {item.kind === "time_block" ? <label className="mt-2 block text-11 text-fg-muted">开始时间<input data-testid="inspector-time" type="time" className={FIELD} value={item.startsAt ?? ""} onChange={(event) => commitTime(event.target.value)} /></label> : <label className="mt-2 block text-11 text-fg-muted">结束日期<input data-testid="inspector-end-date" type="date" className={FIELD} value={item.endsDate ?? ""} onChange={(event) => commit({ endsDate: event.target.value || null })} /></label>}
      </div>
      <div className="grid grid-cols-2 gap-2">
        <label className="mt-2 block text-11 text-fg-muted">预估分钟<input data-testid="inspector-estimated" type="number" min={0} className={FIELD} value={estimate} onChange={(event) => setEstimate(event.target.value)} onBlur={commitEstimate} onKeyDown={(event) => { if (event.key === "Enter") commitEstimate(); }} /></label>
        <label className="mt-2 block text-11 text-fg-muted">项目<select data-testid="inspector-project" className={FIELD} value={item.projectId} onChange={(event) => commit({ projectId: event.target.value })}>{projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}</select></label>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        <button type="button" data-testid="inspector-fill-block" title={item.kind === "time_block" ? "按块时长填入时段" : "仅时间块（time_block）可填入时段"} disabled={item.kind !== "time_block"} className="btn ghost sm disabled:opacity-40" onClick={fillBlock}>按块时长填入</button>
        {item.plainDate ? <button type="button" data-testid="inspector-to-inbox" title="移除日期，收回收件箱" className="btn ghost sm" onClick={toInbox}>回收收件箱</button> : null}
      </div>
      <div className="mt-3 text-11 text-fg-muted">实际 {item.actualMinutes ?? 0} 分钟 / 预估 {item.estimatedMinutes ?? 0} 分钟</div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {timerOn ? <><button type="button" data-testid="timer-toggle" className="btn primary sm" onClick={() => void timer(activeTimer.paused ? "resume" : "pause")}>{activeTimer.paused ? "继续计时" : "暂停"}</button><button type="button" data-testid="timer-stop" className="btn sm" onClick={() => void timer("stop")}>停止并回写</button></> : <button type="button" data-testid="timer-start" className="btn sm" onClick={() => void timer("start", item.id)}>开始专注</button>}
      </div>
      {timerOn ? <div data-testid="schedule-timer-active" className="mt-1.5 text-11 text-sky-400">专注计时中{activeTimer.paused ? " · 已暂停" : ""}</div> : null}
    </div>
  );
}
