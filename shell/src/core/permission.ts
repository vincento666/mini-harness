/**
 * 围栏两条轴的派生：只读 durable 记录，不发请求。
 *
 * 「当前权限」= 最后一条带 `approval` 的 `turn/start`；没有这样的记录时回落
 * `session/start.payload`（旧日志与「还没跑过轮」两档）。与 resume 共享规则、不共享代码。
 * 壳只给用户看三模式，协议与内核仍是两条独立轴。
 */

import type { EventRecord } from "./events";
import type { Preset } from "./workspaces";

export type SandboxLevel = "read-only" | "workspace-write" | "danger-full-access";
export type ApprovalMode = "ask" | "auto";
export type PermissionMode = Preset | "custom";

export interface PermissionAxes {
  sandbox: SandboxLevel | null;
  approval: ApprovalMode | null;
}

export const SANDBOX_LABEL: Readonly<Record<SandboxLevel, string>> = {
  "read-only": "只读",
  "workspace-write": "工作区可写",
  "danger-full-access": "完全访问",
};

export const APPROVAL_LABEL: Readonly<Record<ApprovalMode, string>> = {
  ask: "逐次询问",
  auto: "自动批准",
};

export const PERMISSION_MODE_LABEL: Readonly<Record<Preset, string>> = {
  readonly: "只读",
  standard: "工作区可写",
  full: "完全访问",
};

function axesOf(payload: Record<string, unknown>): PermissionAxes | null {
  const approval = payload.approval;
  if (typeof approval !== "string" || approval === "") return null;
  const sandbox = payload.sandbox;
  return {
    sandbox: typeof sandbox === "string" && sandbox !== "" ? (sandbox as SandboxLevel) : null,
    approval: approval as ApprovalMode,
  };
}

/** 当前权限；两处都没有时 `null`（不伪造默认档位）。 */
export function currentPermission(records: readonly EventRecord[]): PermissionAxes | null {
  for (let index = records.length - 1; index >= 0; index -= 1) {
    const record = records[index]!;
    if (record.type !== "turn/start") continue;
    const axes = axesOf(record.payload);
    if (axes !== null) return axes;
  }
  const start = records.find((item) => item.type === "session/start") ?? null;
  return start === null ? null : axesOf(start.payload);
}

/** 两条轴反查壳侧模式：只有三种标准组合是命名模式，其余是 `custom`。 */
export function modeOf(sandbox: string | null, approval: string | null): PermissionMode {
  if (sandbox === "read-only" && approval === "ask") return "readonly";
  if (sandbox === "workspace-write" && approval === "ask") return "standard";
  if (sandbox === "danger-full-access" && approval === "auto") return "full";
  return "custom";
}

function sandboxLabel(sandbox: string | null): string {
  return sandbox !== null && sandbox in SANDBOX_LABEL
    ? SANDBOX_LABEL[sandbox as SandboxLevel]
    : "—";
}

function approvalLabel(approval: string | null): string {
  return approval !== null && approval in APPROVAL_LABEL
    ? APPROVAL_LABEL[approval as ApprovalMode]
    : "—";
}

/** 控件的显示文本：标准模式给模式名，`custom` 给两条轴，缺记录给 `—`。 */
export function permissionLabel(axes: PermissionAxes | null): string {
  if (axes === null) return "—";
  const mode = modeOf(axes.sandbox, axes.approval);
  if (mode !== "custom") return PERMISSION_MODE_LABEL[mode];
  return `${sandboxLabel(axes.sandbox)} · ${approvalLabel(axes.approval)}`;
}
