import { useEffect } from "react";
import { localTime, resultLabel, scheduleSummary } from "../core/schedules";
import { useAppStore } from "../stores/app";
import IconButton from "./IconButton";

const NOTICE = "应用运行时执行；睡眠或关掉应用期间错过的时刻，唤醒后只补一次。";

/** 定时任务面板：列表、启停与最近结果（ADR-0071）。 */
export default function SchedulesPanel() {
  const tasks = useAppStore((state) => state.schedules);
  const error = useAppStore((state) => state.schedulesError);
  const loadSchedules = useAppStore((state) => state.loadSchedules);
  const patchSchedule = useAppStore((state) => state.patchSchedule);
  const removeSchedule = useAppStore((state) => state.removeSchedule);

  // 面板只在打开时挂载：挂载即拉一次，不在首屏偷跑请求。
  useEffect(() => {
    void loadSchedules();
  }, [loadSchedules]);

  return (
    <div className="flex flex-col gap-3" data-testid="schedules-panel">
      <div className="flex items-center justify-between">
        <h2 id="schedules-title" className="text-sm font-medium text-fg">
          定时任务
        </h2>
      </div>
      <p className="text-xs text-fg-secondary" data-testid="schedules-notice">
        {NOTICE}
      </p>
      {error === null ? null : (
        <p className="text-xs text-red-400" data-testid="schedules-error">
          {error}
        </p>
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
