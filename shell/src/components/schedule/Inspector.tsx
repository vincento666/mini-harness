import { KIND_LABEL, STATUS_LABEL, type ScheduleItem } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
import Icon from "../icons";

const FIELD = "h-8 w-full rounded-md border border-line bg-surface px-2 text-xs text-fg disabled:opacity-100";

export default function Inspector({ item, onClose }: { item: ScheduleItem; onClose: () => void }) {
  const projects = useScheduleStore((state) => state.projects);
  const project = projects.find((entry) => entry.id === item.projectId);
  const select = (testId: string, label: string, value: string, options: [string, string][]) => <label className="mt-2 block text-11 text-fg-muted">{label}<select data-testid={testId} className={FIELD} value={value} disabled>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>;
  const input = (testId: string, label: string, type: string, value: string | number, readOnly = false) => <label className="mt-2 block text-11 text-fg-muted">{label}<input data-testid={testId} type={type} className={FIELD} value={value} disabled={!readOnly} readOnly={readOnly} /></label>;
  return (
    <div data-testid="schedule-inspector" className="absolute bottom-2.5 right-2.5 z-20 max-h-[80%] w-[306px] max-w-[calc(100%-20px)] overflow-auto rounded-xl border border-line-strong bg-surface-raised p-3 shadow-float">
      <div className="flex h-9 items-center text-sm font-semibold text-fg">检查器<button type="button" data-testid="inspector-close" aria-label="收起检查器" title="收起检查器" className="ml-auto inline-flex h-6 w-6 items-center justify-center rounded text-fg-muted hover:bg-surface-hover" onClick={onClose}><Icon name="close" size={14} /></button></div>
      {input("inspector-title", "标题", "text", item.title, true)}
      <div className="grid grid-cols-2 gap-2">{select("inspector-kind", "类型", item.kind, [[item.kind, KIND_LABEL[item.kind]]])}{select("inspector-status", "状态", item.status, [[item.status, STATUS_LABEL[item.status]]])}</div>
      <div className="grid grid-cols-2 gap-2">{input("inspector-date", "日期", "date", item.plainDate ?? "")}{input("inspector-end-date", "结束日期", "date", item.endsDate ?? "")}</div>
      <div className="grid grid-cols-2 gap-2">{item.kind === "time_block" ? input("inspector-time", "开始时间", "time", item.startsAt ?? "") : null}{input("inspector-estimated", "预估分钟", "number", item.estimatedMinutes ?? 0)}</div>
      {select("inspector-project", "项目", item.projectId, [[item.projectId, project?.title ?? item.projectId]])}
      <div className="mt-3 text-11 text-fg-muted">实际 {item.actualMinutes ?? 0} 分钟 / 预估 {item.estimatedMinutes ?? 0} 分钟</div>
    </div>
  );
}
