import { useState } from "react";
import { formatScheduleCN, inScheduleScope, isReview, KIND_LABEL, STATUS_LABEL } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";

export default function TableView() {
  const [query, setQuery] = useState("");
  const { items, projects, scope, selectedId, selectItem } = useScheduleStore();
  const needle = query.trim().toLowerCase();
  const rows = items.filter((item) => inScheduleScope(item, scope) && (needle === "" || item.title.toLowerCase().includes(needle)) && !(item.kind === "milestone" && item.projectId === "personal"));
  return (
    <div data-testid="schedule-table" className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-none items-center gap-2 border-b border-line px-2.5 py-2">
        <input data-testid="schedule-table-search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="按标题搜索" className="h-7 max-w-[260px] flex-1 rounded-md border border-line bg-surface-raised px-2 text-xs text-fg focus-visible:ring-1 focus-visible:ring-sky-400" />
        <span className="text-11 text-fg-muted">只读表格 · 点击行在检查器中编辑</span>
      </div>
      <div className="min-h-0 flex-1 overflow-auto"><table className="w-full border-collapse text-xs">
        <thead><tr className="text-left text-11 text-fg-muted">{["标题", "项目", "类型", "状态", "日期", "工时(实/估)"].map((heading) => <th key={heading} className="border-b border-line px-3 py-2 font-medium">{heading}</th>)}</tr></thead>
        <tbody>{rows.map((item) => { const project = projects.find((entry) => entry.id === item.projectId); return (
          <tr key={item.id} data-testid={`schedule-row-${item.id}`} data-selected={selectedId === item.id} onClick={() => selectItem(item.id)} className={`cursor-pointer border-b border-line ${selectedId === item.id ? "bg-surface-hover" : "hover:bg-surface-hover/60"}`}>
            <td className="px-3 py-2 font-medium">{item.title}</td><td className="px-3 py-2 text-fg-muted">{project?.title ?? "—"}</td><td className="px-3 py-2 text-fg-muted">{isReview(item) ? "验收块" : (KIND_LABEL[item.kind] ?? "任务")}</td><td className="px-3 py-2 text-fg-muted">{STATUS_LABEL[item.status] ?? "计划中"}</td><td className="px-3 py-2 text-fg-muted">{item.plainDate ? formatScheduleCN(item.plainDate) : "待排期"}</td><td className="px-3 py-2 text-fg-muted">{item.actualMinutes ?? 0} / {item.estimatedMinutes ?? 0}m</td>
          </tr>
        ); })}</tbody>
      </table></div>
    </div>
  );
}
