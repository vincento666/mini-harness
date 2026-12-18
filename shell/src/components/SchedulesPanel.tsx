import { useEffect, useState } from "react";
import {
  NO_PERMISSIONS,
  defaultTimezone,
  draftProblem,
  localTime,
  permissionWarnings,
  resultLabel,
  scheduleSummary,
  type ScheduleDraft,
  type SchedulePermissions,
  type ScheduleTask,
} from "../core/schedules";
import { useAppStore } from "../stores/app";
import IconButton from "./IconButton";

const NOTICE = "应用运行时执行；睡眠或关掉应用期间错过的时刻，唤醒后只补一次。";

function blankDraft(workspace: string): ScheduleDraft {
  return {
    name: "",
    prompt: "",
    kind: "cron",
    expression: "0 9 * * *",
    timezone: defaultTimezone(),
    workspace,
    provider_id: "",
    permissions: NO_PERMISSIONS,
  };
}

function draftOf(task: ScheduleTask): ScheduleDraft {
  return {
    name: task.name,
    prompt: task.prompt,
    kind: task.kind,
    expression: task.expression,
    timezone: task.timezone,
    workspace: task.workspace,
    provider_id: task.provider_id,
    permissions: task.permissions,
  };
}

/** 定时任务面板：列表、启停、新建/编辑与三条权限警示（ADR-0071）。 */
export default function SchedulesPanel() {
  const tasks = useAppStore((state) => state.schedules);
  const error = useAppStore((state) => state.schedulesError);
  const providers = useAppStore((state) => state.providers);
  const workspacePath = useAppStore(
    (state) =>
      state.workspaceState.workspaces.find((item) => item.id === state.selectedWorkspaceId)?.path ??
      state.workspaceState.workspaces[0]?.path ??
      "",
  );
  const loadSchedules = useAppStore((state) => state.loadSchedules);
  const createSchedule = useAppStore((state) => state.createSchedule);
  const patchSchedule = useAppStore((state) => state.patchSchedule);
  const removeSchedule = useAppStore((state) => state.removeSchedule);

  const [editing, setEditing] = useState<string | "new" | null>(null);
  const [draft, setDraft] = useState<ScheduleDraft>(() => blankDraft(""));
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // 面板只在打开时挂载：挂载即拉一次，不在首屏偷跑请求。
  useEffect(() => {
    void loadSchedules();
  }, [loadSchedules]);

  const beginCreate = (): void => {
    setDraft(blankDraft(workspacePath));
    setEditing("new");
    setFormError(null);
  };

  const beginEdit = (task: ScheduleTask): void => {
    setDraft(draftOf(task));
    setEditing(task.id);
    setFormError(null);
  };

  const change = <Key extends keyof ScheduleDraft>(key: Key, value: ScheduleDraft[Key]): void => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const changePermission = (key: keyof SchedulePermissions, value: boolean): void => {
    setDraft((current) => ({
      ...current,
      permissions: { ...current.permissions, [key]: value },
    }));
  };

  const submit = async (): Promise<void> => {
    const problem = draftProblem(draft);
    if (problem !== null) {
      setFormError(problem);
      return;
    }
    setSaving(true);
    const ok =
      editing === "new" ? await createSchedule(draft) : await patchSchedule(String(editing), draft);
    setSaving(false);
    if (!ok) {
      setFormError("保存失败，宿主拒绝了这次修改。");
      return;
    }
    setEditing(null);
    setFormError(null);
  };

  const warnings = permissionWarnings(draft.permissions);

  return (
    <div className="flex flex-col gap-3" data-testid="schedules-panel">
      <div className="flex items-center justify-between">
        <h2 id="schedules-title" className="text-sm font-medium text-fg">
          定时任务
        </h2>
        <button
          type="button"
          className="text-xs text-accent"
          data-testid="schedule-new"
          onClick={beginCreate}
        >
          新建
        </button>
      </div>
      <p className="text-xs text-fg-secondary" data-testid="schedules-notice">
        {NOTICE}
      </p>
      {error === null ? null : (
        <p className="text-xs text-red-400" data-testid="schedules-error">
          {error}
        </p>
      )}

      {editing === null ? null : (
        <form
          className="flex flex-col gap-2 rounded-lg border border-line p-3"
          data-testid="schedule-form"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <label className="text-xs text-fg-secondary" htmlFor="schedule-name">
            名称
          </label>
          <input
            id="schedule-name"
            data-testid="schedule-name"
            className="settings-input"
            value={draft.name}
            onChange={(event) => change("name", event.target.value)}
          />
          <label className="text-xs text-fg-secondary" htmlFor="schedule-prompt">
            任务内容
          </label>
          <textarea
            id="schedule-prompt"
            data-testid="schedule-prompt"
            className="settings-input h-20"
            value={draft.prompt}
            onChange={(event) => change("prompt", event.target.value)}
          />
          <div className="flex gap-2">
            <select
              data-testid="schedule-kind"
              aria-label="表达式类型"
              className="settings-input"
              value={draft.kind}
              onChange={(event) => change("kind", event.target.value as ScheduleDraft["kind"])}
            >
              <option value="cron">cron</option>
              <option value="interval">固定间隔</option>
            </select>
            <input
              data-testid="schedule-expression"
              aria-label="表达式"
              className="settings-input grow"
              placeholder={draft.kind === "cron" ? "0 9 * * *" : "15m"}
              value={draft.expression}
              onChange={(event) => change("expression", event.target.value)}
            />
          </div>
          <div className="flex gap-2">
            <input
              data-testid="schedule-timezone"
              aria-label="时区"
              className="settings-input grow"
              value={draft.timezone}
              onChange={(event) => change("timezone", event.target.value)}
            />
            <input
              data-testid="schedule-workspace"
              aria-label="工作目录"
              className="settings-input grow"
              placeholder="绝对路径"
              value={draft.workspace}
              onChange={(event) => change("workspace", event.target.value)}
            />
          </div>
          <select
            data-testid="schedule-provider"
            aria-label="模型服务"
            className="settings-input"
            value={draft.provider_id}
            onChange={(event) => change("provider_id", event.target.value)}
          >
            <option value="">跟随宿主默认</option>
            {providers.map((provider) => (
              <option key={provider.id} value={provider.id}>
                {provider.mode === "preset" ? provider.preset : provider.base_url}
              </option>
            ))}
          </select>
          <fieldset className="flex flex-col gap-1">
            <legend className="text-xs text-fg-secondary">无人值守权限（默认全关）</legend>
            {(
              [
                ["danger_full_access", "完全访问（危险）"],
                ["auto_approval", "自动批准（危险）"],
                ["network", "允许联网"],
              ] as Array<[keyof SchedulePermissions, string]>
            ).map(([key, label]) => (
              <label key={key} className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  data-testid={`schedule-permission-${key}`}
                  checked={draft.permissions[key]}
                  onChange={(event) => changePermission(key, event.target.checked)}
                />
                {label}
              </label>
            ))}
          </fieldset>
          {warnings.map((warning) => (
            <p key={warning} className="text-xs text-amber-400" data-testid="schedule-warning">
              {warning}
            </p>
          ))}
          {formError === null ? null : (
            <p className="text-xs text-red-400" data-testid="schedule-form-error">
              {formError}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              className="text-xs text-fg-secondary"
              data-testid="schedule-cancel"
              onClick={() => setEditing(null)}
            >
              取消
            </button>
            <button
              type="submit"
              className="text-xs text-accent"
              data-testid="schedule-save"
              disabled={saving}
            >
              {editing === "new" ? "创建" : "保存"}
            </button>
          </div>
        </form>
      )}

      {tasks.length === 0 ? (
        <p className="text-xs text-fg-secondary" data-testid="schedules-empty">
          还没有定时任务。
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {tasks.map((task) => (
            <li
              key={task.id}
              className="rounded-lg border border-line p-2"
              data-testid={`schedule-row-${task.id}`}
            >
              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  aria-label={`启用 ${task.name}`}
                  data-testid={`schedule-toggle-${task.id}`}
                  checked={task.enabled}
                  onChange={(event) => void patchSchedule(task.id, { enabled: event.target.checked })}
                />
                <span className="grow text-sm text-fg">{task.name}</span>
                <IconButton
                  dense
                  label="编辑"
                  icon="edit"
                  testId={`schedule-edit-${task.id}`}
                  onClick={() => beginEdit(task)}
                />
                <IconButton
                  dense
                  label="删除"
                  icon="close"
                  testId={`schedule-delete-${task.id}`}
                  onClick={() => void removeSchedule(task.id)}
                />
              </div>
              <p className="text-xs text-fg-secondary">
                {scheduleSummary(task.kind, task.expression, task.timezone)}
              </p>
              <p className="text-xs text-fg-secondary" data-testid={`schedule-next-${task.id}`}>
                下次运行：{localTime(task.next_run_at)}
              </p>
              <p className="text-xs text-fg-secondary" data-testid={`schedule-result-${task.id}`}>
                最近一次：{resultLabel(task.last_run)}
              </p>
              {task.paused_reason === null ? null : (
                <p className="text-xs text-amber-400" data-testid={`schedule-paused-${task.id}`}>
                  已自动暂停：{task.paused_reason}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
