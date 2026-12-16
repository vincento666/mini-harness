import { useState, type FormEvent } from "react";
import {
  PROVIDER_PRESETS,
  presetByKey,
  type ProviderPreset,
} from "../core/provider-presets";
import type { Profile } from "../runtime/prefs";
import { useAppStore } from "../stores/app";
import Dialog from "./Dialog";

interface Props {
  onClose: () => void;
}

function initialText(preset: ProviderPreset): { model: string; base_url: string; api_key_env: string; proxy: string } {
  return {
    model: preset.model,
    base_url: preset.base_url,
    api_key_env: preset.api_key_env,
    proxy: "",
  };
}

/** 首次启动的 provider 引导：只收环境变量名，不要求 session id，也不收密钥值。 */
export default function StartDialog({ onClose }: Props) {
  const settings = useAppStore((state) => state.settings);
  const updateSettings = useAppStore((state) => state.updateSettings);
  const [presetKey, setPresetKey] = useState(PROVIDER_PRESETS[0]!.key);
  const [text, setText] = useState(() => initialText(presetByKey(presetKey)));
  const [error, setError] = useState<string | null>(null);
  const preset = presetByKey(presetKey);

  function choosePreset(key: string) {
    setPresetKey(key);
    setText(initialText(presetByKey(key)));
    setError(null);
  }

  function update(key: keyof typeof text, value: string) {
    setText((previous) => ({ ...previous, [key]: value }));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const model = text.model.trim() || preset.model;
    const baseUrl = text.base_url.trim() || preset.base_url;
    const apiKeyEnv = text.api_key_env.trim() || preset.api_key_env;
    if (model === "" || baseUrl === "" || apiKeyEnv === "") {
      setError("自定义预设需要同时填写 model、base_url 与 api_key_env");
      return;
    }
    const existing = settings.profiles[0];
    const resolved: Profile = {
      name: existing?.name.trim() || "默认",
      provider: preset.provider,
      model,
      base_url: baseUrl,
      api_key_env: apiKeyEnv,
      proxy: text.proxy.trim(),
    };
    if (existing?.window !== undefined) resolved.window = existing.window;
    if (existing?.reserve !== undefined) resolved.reserve = existing.reserve;
    updateSettings({
      ...settings,
      profiles: existing === undefined ? [resolved] : [resolved, ...settings.profiles.slice(1)],
    });
    onClose();
  }

  return (
    <Dialog labelId="start-title" testId="start-dialog" onClose={onClose}>
      <form data-testid="start-panel" className="space-y-3" onSubmit={submit}>
        <div className="space-y-1">
          <h2 id="start-title" className="text-sm font-medium text-fg">
            连接模型服务
          </h2>
          <p className="text-xs text-fg-muted">
            保存为默认 provider / model；之后可在设置里修改。会话 ID 由宿主生成，这里不需要填。
          </p>
        </div>

        <label className="block space-y-1">
          <span className="text-xs text-fg-secondary">预设</span>
          <select
            data-testid="start-preset"
            className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
            value={presetKey}
            onChange={(event) => choosePreset(event.target.value)}
          >
            {PROVIDER_PRESETS.map((item) => (
              <option key={item.key} value={item.key}>
                {item.label}
              </option>
            ))}
          </select>
        </label>

        <label className="block space-y-1">
          <span className="text-xs text-fg-secondary">model</span>
          <input
            data-testid="start-model"
            className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
            value={text.model}
            placeholder="默认取预设"
            onChange={(event) => update("model", event.target.value)}
          />
        </label>

        <details data-testid="start-advanced" className="space-y-2">
          <summary className="cursor-pointer text-xs text-fg-secondary">高级</summary>
          <div className="mt-2 space-y-2">
            <label className="block space-y-1">
              <span className="text-xs text-fg-muted">base_url（空则用预设）</span>
              <input
                data-testid="start-base-url"
                className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs"
                value={text.base_url}
                onChange={(event) => update("base_url", event.target.value)}
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs text-fg-muted">api_key_env（只填环境变量名）</span>
              <input
                data-testid="start-api-key-env"
                className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs"
                value={text.api_key_env}
                onChange={(event) => update("api_key_env", event.target.value)}
              />
            </label>
            <label className="block space-y-1">
              <span className="text-xs text-fg-muted">proxy（空则直连）</span>
              <input
                data-testid="start-proxy"
                className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs"
                value={text.proxy}
                onChange={(event) => update("proxy", event.target.value)}
              />
            </label>
          </div>
        </details>

        {error === null ? null : (
          <p data-testid="start-error" className="text-xs text-red-400">
            {error}
          </p>
        )}

        <div className="flex items-center gap-2">
          <button
            data-testid="start-submit"
            type="submit"
            className="rounded bg-fg px-3 py-1 text-sm font-medium text-surface"
          >
            保存并开始
          </button>
          <button
            data-testid="start-skip"
            type="button"
            className="text-sm text-fg-secondary"
            onClick={onClose}
          >
            稍后
          </button>
        </div>
      </form>
    </Dialog>
  );
}
