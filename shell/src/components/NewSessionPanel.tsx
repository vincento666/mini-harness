import { useEffect, useState, type FormEvent } from "react";
import {
  PRESET_AXES,
  normalizePath,
  planSessionBody,
  type Preset,
  type SessionBody,
  type Workspace,
} from "../core/workspaces";
import type { CreateSessionBody } from "../runtime/types";
import type { Settings } from "../runtime/prefs";
import { useAppStore } from "../stores/app";
import NewWorkspacePanel from "./NewWorkspacePanel";

const PRESET_LABEL: Record<Preset, string> = {
  standard: "标准",
  readonly: "只读",
  full: "完全访问",
};

const PRESET_ORDER: Preset[] = ["standard", "readonly", "full"];

function presetOf(body: SessionBody): Preset {
  if (body.sandbox === "danger-full-access") return "full";
  if (body.sandbox === "read-only") return "readonly";
  return "standard";
}

function fieldsOf(body: SessionBody, target: Workspace | null, settings: Settings) {
  const number = (value: number | undefined) => (value === undefined ? "" : String(value));
  return {
    provider: body.provider ?? "",
    fixture: body.fixture ?? "",
    workspace: target?.path ?? settings.defaults.workspace ?? "",
    model: body.model ?? "",
    base_url: body.base_url ?? "",
    api_key_env: body.api_key_env ?? "",
    proxy: body.proxy ?? "",
    append_system_prompt: body.append_system_prompt ?? "",
    max_steps: number(body.max_steps),
    window: number(body.window),
    reserve: number(body.reserve),
  };
}

interface FieldProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

function Field({ id, label, value, onChange, placeholder }: FieldProps) {
  return (
    <label className="block space-y-1">
      <span className="text-xs text-neutral-400">{label}</span>
      <input
        data-testid={`field-${id}`}
        className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-sm focus:border-neutral-500"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

interface Props {
  onClose: () => void;
  /** 面板打开时的目标工作区；缺省跟随当前选中态。 */
  defaultWorkspaceId?: string | null;
}

export default function NewSessionPanel({ onClose, defaultWorkspaceId }: Props) {
  const createSession = useAppStore((state) => state.createSession);
  const createError = useAppStore((state) => state.createError);
  const capabilities = useAppStore((state) => state.health?.capabilities ?? null);
  const settings = useAppStore((state) => state.settings);
  const workspaces = useAppStore((state) => state.workspaceState.workspaces);
  const selectedWorkspaceId = useAppStore((state) => state.selectedWorkspaceId);
  const workspaceErrors = useAppStore((state) => state.workspaceErrors);

  const [targetId, setTargetId] = useState<string | null>(
    defaultWorkspaceId !== undefined ? defaultWorkspaceId : selectedWorkspaceId,
  );
  const target = workspaces.find((item) => item.id === targetId) ?? null;
  const plan = planSessionBody(target, settings, capabilities);
  const [preset, setPreset] = useState<Preset>(presetOf(plan.body));
  const [text, setText] = useState(fieldsOf(plan.body, target, settings));
  const [localError, setLocalError] = useState<string | null>(null);

  // 换目标（含面板内新建工作区）时按同一解析重填一次；提交的覆盖值不写回。
  useEffect(() => {
    const nextTarget = workspaces.find((item) => item.id === targetId) ?? null;
    const nextPlan = planSessionBody(nextTarget, settings, capabilities);
    setPreset(presetOf(nextPlan.body));
    setText(fieldsOf(nextPlan.body, nextTarget, settings));
    // 只在目标变化时重填。
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [targetId]);

  const dangerAllowed =
    capabilities?.allow_danger_full_access === true &&
    capabilities?.allow_auto_approval === true;
  const unavailable = workspaceErrors[targetId ?? "ungrouped"] ?? null;
  const needsWorkspace = workspaces.length === 0 && text.workspace.trim() === "";
  const disabled = unavailable !== null || needsWorkspace || (preset === "full" && !dangerAllowed);

  function update(key: keyof typeof text, value: string) {
    setText((previous) => ({ ...previous, [key]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    const workspace = text.workspace.trim();
    if (workspace !== "" && normalizePath(workspace) === null) {
      setLocalError("workspace 必须是绝对路径");
      return;
    }
    const body: CreateSessionBody = { ...PRESET_AXES[preset] };
    type StringField = Exclude<keyof CreateSessionBody, "max_steps" | "window" | "reserve">;
    const strings: Array<[StringField, string]> = [
      ["provider", text.provider],
      ["fixture", text.fixture],
      ["workspace", workspace],
      ["model", text.model],
      ["base_url", text.base_url],
      ["api_key_env", text.api_key_env],
      ["proxy", text.proxy],
      ["append_system_prompt", text.append_system_prompt],
    ];
    for (const [key, value] of strings) {
      if (value.trim() !== "") body[key] = value.trim();
    }
    const numbers = [
      ["max_steps", text.max_steps],
      ["window", text.window],
      ["reserve", text.reserve],
    ] as const;
    for (const [key, value] of numbers) {
      if (value.trim() === "") continue;
      const parsed = Number(value);
      if (!Number.isInteger(parsed)) {
        setLocalError(`${key} 必须是整数`);
        return;
      }
      body[key] = parsed;
    }
    if (await createSession(body)) onClose();
  }

  return (
    <form
      data-testid="new-session-panel"
      className="space-y-3 border-b border-neutral-800 bg-neutral-900/60 p-3"
      onSubmit={(event) => void submit(event)}
    >
      <h2 id="new-session-title" className="text-sm font-medium">自定义新建</h2>

      <label className="block space-y-1">
        <span className="text-xs text-neutral-400">目标分组</span>
        <select
          data-testid="field-target"
          className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-sm"
          value={targetId ?? ""}
          onChange={(event) => setTargetId(event.target.value === "" ? null : event.target.value)}
        >
          <option value="">未分组</option>
          {workspaces.map((item) => (
            <option key={item.id} value={item.id}>
              {item.title.trim() === "" ? item.path : item.title}
            </option>
          ))}
        </select>
      </label>

      <p data-testid="target-summary" className="text-xs text-neutral-500">
        将使用：{target?.title.trim() || (target === null ? "未分组" : target.path)} ·{" "}
        {PRESET_LABEL[preset]} · {plan.body.model ?? "宿主默认"}
      </p>
      {plan.fallbackReason === null ? null : (
        <p data-testid="target-fallback" className="text-xs text-amber-400">
          {plan.fallbackReason}
        </p>
      )}
      {unavailable === null ? null : (
        <p data-testid="target-unavailable" className="text-xs text-red-400">
          {unavailable}
        </p>
      )}

      {workspaces.length === 0 ? <NewWorkspacePanel onCreated={setTargetId} /> : null}

      <div className="flex gap-1">
        {PRESET_ORDER.map((value) => (
          <button
            key={value}
            type="button"
            data-testid={`preset-${value}`}
            data-active={preset === value}
            disabled={value === "full" && !dangerAllowed}
            onClick={() => setPreset(value)}
            className={`rounded border px-2 py-1 text-xs ${
              preset === value
                ? "border-neutral-400 text-neutral-100"
                : "border-neutral-700 text-neutral-400"
            } disabled:opacity-40`}
          >
            {PRESET_LABEL[value]}
          </button>
        ))}
      </div>
      {!dangerAllowed ? (
        <p data-testid="preset-full-reason" className="text-xs text-neutral-500">
          完全访问需要宿主启动 --allow-danger-full-access 与 --allow-auto-approval
        </p>
      ) : null}

      <Field
        id="provider"
        label="provider"
        value={text.provider}
        onChange={(value) => update("provider", value)}
        placeholder="mock / openai / deepseek / openrouter"
      />
      <Field
        id="fixture"
        label="fixture（mock 必填）"
        value={text.fixture}
        onChange={(value) => update("fixture", value)}
      />
      <Field
        id="workspace"
        label="workspace"
        value={text.workspace}
        onChange={(value) => update("workspace", value)}
      />
      <Field id="model" label="model" value={text.model} onChange={(value) => update("model", value)} />

      <details className="space-y-2">
        <summary className="cursor-pointer text-xs text-neutral-400">高级</summary>
        <div className="mt-2 space-y-2">
          <Field id="base_url" label="base_url" value={text.base_url} onChange={(value) => update("base_url", value)} />
          <Field id="api_key_env" label="api_key_env" value={text.api_key_env} onChange={(value) => update("api_key_env", value)} />
          <Field id="proxy" label="proxy" value={text.proxy} onChange={(value) => update("proxy", value)} />
          <Field id="append_system_prompt" label="append_system_prompt" value={text.append_system_prompt} onChange={(value) => update("append_system_prompt", value)} />
          <Field id="max_steps" label="max_steps" value={text.max_steps} onChange={(value) => update("max_steps", value)} />
          <Field id="window" label="window" value={text.window} onChange={(value) => update("window", value)} />
          <Field id="reserve" label="reserve" value={text.reserve} onChange={(value) => update("reserve", value)} />
        </div>
      </details>

      {localError !== null ? (
        <p data-testid="new-session-error" className="text-xs text-red-400">
          {localError}
        </p>
      ) : null}
      {createError !== null ? (
        <p data-testid="new-session-api-error" className="text-xs text-red-400">
          {createError}
        </p>
      ) : null}

      <div className="flex gap-2">
        <button
          data-testid="new-session-submit"
          type="submit"
          disabled={disabled}
          className="rounded bg-neutral-100 px-3 py-1 text-sm font-medium text-neutral-900 disabled:opacity-40"
        >
          创建
        </button>
        <button type="button" className="text-sm text-neutral-400" onClick={onClose}>
          取消
        </button>
      </div>
    </form>
  );
}
