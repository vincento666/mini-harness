/**
 * 定时任务的纯展示与表单校验：不碰 fetch / 定时器 / DOM / React。
 *
 * 「下次运行」「最近一次结果」都是宿主算好的事实，这里只负责翻译成中文；时间按浏览器本地
 * 时区渲染，但宿主返回的永远是 UTC ISO（`next_run_at`）。
 */

export type ScheduleKind = "cron" | "interval";
export type ScheduleRunResult = "success" | "failure" | "skipped";

export interface SchedulePermissions {
  danger_full_access: boolean;
  auto_approval: boolean;
  network: boolean;
}

export interface ScheduleLastRun {
  at: string;
  result: ScheduleRunResult;
  reason: string;
  session_id: string;
}

export interface ScheduleTask {
  id: string;
  name: string;
  prompt: string;
  kind: ScheduleKind;
  expression: string;
  timezone: string;
  workspace: string;
  provider_id: string;
  permissions: SchedulePermissions;
  enabled: boolean;
  created_at: string;
  next_run_at: string | null;
  last_run: ScheduleLastRun | null;
  consecutive_failures: number;
  paused_reason: string | null;
}

/** 新建 / 编辑表单的草稿：与宿主请求体同形（`enabled` 不在这里，启停是单独动作）。 */
export interface ScheduleDraft {
  name: string;
  prompt: string;
  kind: ScheduleKind;
  expression: string;
  timezone: string;
  workspace: string;
  provider_id: string;
  permissions: SchedulePermissions;
}

export const NO_PERMISSIONS: SchedulePermissions = {
  danger_full_access: false,
  auto_approval: false,
  network: false,
};

const INTERVALS: Record<string, string> = { s: "秒", m: "分钟", h: "小时", d: "天" };

/** 能力键 `capabilities.schedules`（上限条数）→ 可用条数；缺失或非法是 0（不显示入口）。 */
export function scheduleLimit(value: number | undefined): number {
  return typeof value === "number" && Number.isInteger(value) && value > 0 ? value : 0;
}

export function scheduleSummary(kind: ScheduleKind, expression: string, timezone: string): string {
  if (kind === "interval") {
    const matched = /^(\d+)([smhd])$/.exec(expression.trim());
    if (matched === null) return `每 ${expression}`;
    return `每 ${matched[1]} ${INTERVALS[matched[2]] ?? ""}`.trim();
  }
  return `cron ${expression} · ${timezone}`;
}

const REASONS: Record<string, string> = {
  previous_run_running: "上一次运行尚未结束",
  another_task_running: "另一个任务正在运行",
};

export function translateReason(reason: string): string {
  return REASONS[reason] ?? reason;
}

export function resultLabel(run: ScheduleLastRun | null): string {
  if (run === null) return "还没有运行过";
  if (run.result === "success") return "成功";
  const head = run.result === "skipped" ? "跳过" : "失败";
  return run.reason === "" ? head : `${head}：${translateReason(run.reason)}`;
}

/** 宿主给的是 UTC ISO；界面按浏览器本地时区显示，解析不出来就原样显示。 */
export function localTime(iso: string | null): string {
  if (iso === null || iso === "") return "—";
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) return iso;
  return at.toLocaleString();
}

export function defaultTimezone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

export function draftProblem(draft: ScheduleDraft): string | null {
  if (draft.name.trim() === "") return "名称不能为空";
  if (draft.prompt.trim() === "") return "任务内容不能为空";
  if (draft.expression.trim() === "") return "表达式不能为空";
  if (draft.timezone.trim() === "") return "时区不能为空";
  if (draft.workspace.trim() === "") return "工作目录不能为空";
  return null;
}

/** 打开的每一项权限都给一句明确警示（无人值守的代价）。 */
export function permissionWarnings(permissions: SchedulePermissions): string[] {
  const warnings: string[] = [];
  if (permissions.danger_full_access) {
    warnings.push("完全访问：任务可越过工作目录读写文件，只在信任任务内容时打开。");
  }
  if (permissions.auto_approval) {
    warnings.push("自动批准：无人值守时不再询问，工具调用会被直接执行。");
  }
  if (permissions.network) {
    warnings.push("联网：任务里的工具可以发起网络请求。");
  }
  return warnings;
}
