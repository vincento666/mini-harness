import { useState, type FormEvent } from "react";
import type { CreateSessionBody } from "../runtime/types";
import { useAppStore } from "../stores/app";

type Preset = "standard" | "readonly" | "full";

const PRESET_AXES: Record<Preset, { sandbox: string; approval: string }> = {
  standard: { sandbox: "workspace-write", approval: "ask" },
  readonly: { sandbox: "read-only", approval: "ask" },
  full: { sandbox: "danger-full-access", approval: "auto" },
};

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
        className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-sm outline-none focus:border-neutral-500"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

export default function NewSessionPanel({ onClose }: { onClose: () => void }) {
  const createSession = useAppStore((state) => state.createSession);
  const createError = useAppStore((state) => state.createError);
  const capabilities = useAppStore((state) => state.health?.capabilities);
  const settings = useAppStore((state) => state.settings);
  const profile = settings.profiles[0];
  const defaults = settings.defaults;
  const [preset, setPreset] = useState<Preset>(defaults.preset);
  const [text, setText] = useState({
    provider: profile?.provider ?? "",
    fixture: "",
    workspace: defaults.workspace ?? "",
    model: profile?.model ?? "",
    base_url: profile?.base_url ?? "",
    api_key_env: profile?.api_key_env ?? "",
    proxy: profile?.proxy ?? "",
    append_system_prompt: "",
    max_steps: defaults.max_steps === undefined ? "" : String(defaults.max_steps),
    window: defaults.window === undefined ? "" : String(defaults.window),
    reserve: defaults.reserve === undefined ? "" : String(defaults.reserve),
  });
  const [localError, setLocalError] = useState<string | null>(null);

  const dangerAllowed =
    capabilities?.allow_danger_full_access === true &&
    capabilities?.allow_auto_approval === true;

  function update(key: keyof typeof text, value: string) {
    setText((previous) => ({ ...previous, [key]: value }));
  }

  function applyPreset(next: Preset) {
    setPreset(next);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    const body: CreateSessionBody = { ...PRESET_AXES[preset] };
    type StringField = Exclude<
      keyof CreateSessionBody,
      "max_steps" | "window" | "reserve"
    >;
    const strings: Array<[StringField, string]> = [
      ["provider", text.provider],
      ["fixture", text.fixture],
      ["workspace", text.workspace],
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
      <h2 className="text-sm font-medium">新建任务</h2>

      <div className="flex gap-1">
        {(
          [
            ["standard", "标准", true],
            ["readonly", "只读", true],
            ["full", "完全访问", dangerAllowed],
          ] as const
        ).map(([value, label, enabled]) => (
          <button
            key={value}
            type="button"
            data-testid={`preset-${value}`}
            data-active={preset === value}
            disabled={!enabled}
            onClick={() => applyPreset(value)}
            className={`rounded border px-2 py-1 text-xs ${
              preset === value
                ? "border-neutral-400 text-neutral-100"
                : "border-neutral-700 text-neutral-400"
            } disabled:opacity-40`}
          >
            {label}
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
          className="rounded bg-neutral-100 px-3 py-1 text-sm font-medium text-neutral-900"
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
