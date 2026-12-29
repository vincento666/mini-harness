import { useState, type FormEvent } from "react";
import { KIND_LABEL, type ScheduleItemCreate, type ScheduleKind } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
import Dialog from "../Dialog";

const FIELD = "h-8 w-full rounded-md border border-line bg-surface px-2 text-xs text-fg";

export default function NewNodeDialog({ onClose }: { onClose: () => void }) {
  const projects = useScheduleStore((state) => state.projects);
  const createItem = useScheduleStore((state) => state.createItem);
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<ScheduleKind>("task");
  const [projectId, setProjectId] = useState(projects[0]?.id ?? "personal");
  const [date, setDate] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const value = title.trim();
    if (value === "" || busy) return;
    setBusy(true);
    const body: ScheduleItemCreate = { title: value, kind, projectId, plainDate: date === "" ? null : date };
    const ok = await createItem(body);
    setBusy(false);
    if (ok) onClose();
  };
  return (
    <Dialog labelId="new-node-title" testId="schedule-new-node-dialog" onClose={onClose}>
      <h2 id="new-node-title" className="text-sm font-semibold text-fg">新建节点</h2>
      <p className="mt-0.5 text-11 text-fg-muted">放入收件箱或指定日期；保存后可在检查器中调整。</p>
      <form data-testid="schedule-new-node-form" className="mt-3 flex flex-col gap-2" onSubmit={(event) => void submit(event)}>
        <label className="block text-11 text-fg-muted">标题<input data-testid="new-node-title-input" className={FIELD} value={title} placeholder="新节点" required onChange={(event) => setTitle(event.target.value)} /></label>
        <div className="grid grid-cols-2 gap-2">
          <label className="block text-11 text-fg-muted">类型<select data-testid="new-node-kind" className={FIELD} value={kind} onChange={(event) => setKind(event.target.value as ScheduleKind)}>{(Object.keys(KIND_LABEL) as ScheduleKind[]).map((value) => <option key={value} value={value}>{KIND_LABEL[value]}</option>)}</select></label>
          <label className="block text-11 text-fg-muted">项目<select data-testid="new-node-project" className={FIELD} value={projectId} onChange={(event) => setProjectId(event.target.value)}>{projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}</select></label>
        </div>
        <label className="block text-11 text-fg-muted">日期（留空则放入收件箱）<input data-testid="new-node-date" type="date" className={FIELD} value={date} onChange={(event) => setDate(event.target.value)} /></label>
        <div className="mt-1 flex justify-end gap-2">
          <button type="button" className="btn ghost sm" onClick={onClose}>取消</button>
          <button type="submit" data-testid="new-node-submit" className="btn primary sm" disabled={busy || title.trim() === ""}>创建</button>
        </div>
      </form>
    </Dialog>
  );
}
