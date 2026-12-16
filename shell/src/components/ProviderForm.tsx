/** 启动引导与设置共用的模型服务表单：预设（只填 token）/ 自定义两套互斥模式。
 *
 * token 只经请求发给宿主：这里不写 localStorage、不回显、不拼进 URL。
 */
import { useState, type FormEvent } from "react";
import { PROVIDER_PRESETS, presetByKey } from "../core/provider-presets";
import type { ProviderInput, ProviderView } from "../runtime/types";
import { useAppStore } from "../stores/app";
import Icon from "./icons";

type Mode = "preset" | "custom";

interface Props {
  /** 编辑已有 provider 时传它；token 不回显，留空即沿用宿主里的旧值。 */
  provider?: ProviderView;
  submitLabel: string;
  /** 设置里保存不改变默认 provider；启动引导里保存即设为默认。 */
  makeDefault?: boolean;
  /** 首开还没有宿主访问令牌时传它：先拿到身份，再保存 provider。 */
  onHostToken?: (token: string) => Promise<boolean>;
  onDone: (provider: ProviderView) => void;
}

const TOKEN_HINT = "token 只保存在宿主（0600 文件），不写 localStorage、不进日志、不回显。";

/** 宿主错误信封是 `CODE: detail`；表单只显示 detail，读不出来才用兜底文案。 */
function readableError(message: string | null, fallback: string): string {
  if (message === null) return fallback;
  const matched = /^[A-Z][A-Z0-9_]*:\s*(.*)$/.exec(message);
  const detail = (matched === null ? message : matched[1]!).trim();
  return detail === "" ? fallback : detail;
}

export default function ProviderForm({
  provider,
  submitLabel,
  makeDefault = true,
  onHostToken,
  onDone,
}: Props) {
  const saveProvider = useAppStore((state) => state.saveProvider);
  const fetchProviderModels = useAppStore((state) => state.fetchProviderModels);
  const useProvider = useAppStore((state) => state.useProvider);

  const [mode, setMode] = useState<Mode>(provider?.mode ?? "preset");
  const [presetKey, setPresetKey] = useState(
    provider?.preset ? provider.preset : PROVIDER_PRESETS[0]!.key,
  );
  const [baseUrl, setBaseUrl] = useState(provider?.base_url ?? "");
  const [model, setModel] = useState(provider?.model ?? "");
  const [token, setToken] = useState("");
  const [proxy, setProxy] = useState(provider?.proxy ?? "");
  const [hostToken, setHostToken] = useState("");
  const [advanced, setAdvanced] = useState(false);
  const [stage, setStage] = useState<"form" | "models">("form");
  const [models, setModels] = useState<string[]>([]);
  const [source, setSource] = useState<"remote" | "static">("remote");
  const [detail, setDetail] = useState<string | null>(null);
  const [chosen, setChosen] = useState("");
  const [saved, setSaved] = useState<ProviderView | null>(provider ?? null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const preset = presetByKey(presetKey);
  const keepsToken = token.trim() === "" && saved?.has_token === true;

  function switchMode(next: Mode) {
    if (next === mode) return;
    setMode(next);
    setError(null);
    // 两套模式互斥：切过去就把另一侧填过的东西清空。
    setToken("");
    setBaseUrl("");
    setModel("");
  }

  function inputWith(modelName: string): ProviderInput {
    if (mode === "preset") {
      return {
        id: saved?.id,
        mode,
        preset: presetKey,
        model: modelName === "" ? undefined : modelName,
        token: token.trim() === "" ? undefined : token.trim(),
        proxy: proxy.trim() === "" ? undefined : proxy.trim(),
      };
    }
    return {
      id: saved?.id,
      mode,
      base_url: baseUrl.trim(),
      model: modelName,
      token: token.trim() === "" ? undefined : token.trim(),
      proxy: proxy.trim() === "" ? undefined : proxy.trim(),
    };
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (mode === "preset" && token.trim() === "" && !keepsToken) {
      setError("预设模式需要填 token：宿主用它拉模型列表并创建会话");
      return;
    }
    if (mode === "custom" && (baseUrl.trim() === "" || model.trim() === "")) {
      setError("自定义需要 base_url 与 model（本地端点 token 可留空）");
      return;
    }
    setBusy(true);
    try {
      if (onHostToken !== undefined) {
        const accepted = await onHostToken(hostToken.trim());
        if (!accepted) {
          setError("宿主访问令牌无效：provider 只保存在宿主，先拿到令牌再保存");
          return;
        }
      }
      const created = await saveProvider(inputWith(model.trim()));
      if (created === null) {
        // 失败原因由 store 落进 providersError；这里读最新值，别用渲染时的旧闭包。
        setError(readableError(useAppStore.getState().providersError, "保存 provider 失败"));
        return;
      }
      setSaved(created);
      const listed = await fetchProviderModels(created.id);
      const listedModels =
        listed === null ? (created.model === "" ? [] : [created.model]) : listed.models;
      setModels(listedModels);
      setSource(listed?.source ?? "static");
      setDetail(listed?.detail ?? (listed === null ? "模型列表拉取失败，已回落静态列表" : null));
      setChosen(listed?.provider.model ?? created.model);
      setStage("models");
    } finally {
      setBusy(false);
    }
  }

  async function confirmModel() {
    if (saved === null) return;
    setBusy(true);
    try {
      const persisted = await saveProvider(inputWith(chosen.trim()));
      if (persisted === null) {
        setError(readableError(useAppStore.getState().providersError, "保存默认模型失败"));
        return;
      }
      const final = makeDefault ? await useProvider(persisted.id) : persisted;
      if (final === null) {
        setError(readableError(useAppStore.getState().providersError, "设为默认 provider 失败"));
        return;
      }
      onDone(final);
    } finally {
      setBusy(false);
    }
  }

  if (stage === "models") {
    return (
      <div data-testid="provider-models" className="space-y-3">
        <div className="space-y-1">
          <p className="text-xs font-medium text-fg">选择默认模型</p>
          <p data-testid="provider-models-source" className="text-xs text-fg-muted">
            {source === "remote"
              ? "模型列表来自端点 /models"
              : "拉取不到模型列表，已回落静态列表，可直接保存"}
          </p>
          {detail === null ? null : (
            <p data-testid="provider-models-detail" className="text-xs text-amber-400">
              {detail}
            </p>
          )}
        </div>
        {models.length === 0 ? (
          <label className="block space-y-1">
            <span className="text-xs text-fg-muted">model</span>
            <input
              data-testid="provider-model-input"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={chosen}
              placeholder="端点没回列表时手动填 model"
              onChange={(event) => setChosen(event.target.value)}
            />
          </label>
        ) : (
          <label className="block space-y-1">
            <span className="text-xs text-fg-muted">model</span>
            <select
              data-testid="provider-model-select"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={chosen}
              onChange={(event) => setChosen(event.target.value)}
            >
              {models.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        )}
        {error === null ? null : (
          <p data-testid="provider-error" className="text-xs text-red-400">
            {error}
          </p>
        )}
        <div className="flex items-center gap-2">
          <button
            data-testid="provider-model-use"
            type="button"
            disabled={busy}
            className="rounded bg-fg px-3 py-1 text-sm font-medium text-surface disabled:opacity-40"
            onClick={() => void confirmModel()}
          >
            使用此模型
          </button>
        </div>
      </div>
    );
  }

  return (
    <form data-testid="provider-form" className="space-y-3" onSubmit={submit}>
      <div className="flex gap-1" role="group" aria-label="配置方式">
        {(
          [
            ["preset", "预设"],
            ["custom", "自定义"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            data-testid={`provider-mode-${value}`}
            type="button"
            aria-pressed={mode === value}
            data-active={mode === value}
            className={`rounded-lg border px-2 py-1 text-xs ${
              mode === value
                ? "border-line-strong text-fg"
                : "border-line text-fg-muted hover:text-fg"
            }`}
            onClick={() => switchMode(value)}
          >
            {label}
          </button>
        ))}
      </div>

      {mode === "preset" ? (
        <>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">预设</span>
            <select
              data-testid="provider-preset"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={presetKey}
              onChange={(event) => {
                setPresetKey(event.target.value);
                // 换预设等于换端点：上一个预设的 token 不能留在输入框里。
                setToken("");
                setError(null);
              }}
            >
              {PROVIDER_PRESETS.map((item) => (
                <option key={item.key} value={item.key}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <p className="text-xs text-fg-muted" data-testid="provider-endpoint">
            端点 {preset.base_url}
          </p>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">token</span>
            <input
              data-testid="provider-token"
              type="password"
              autoComplete="off"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={token}
              placeholder={keepsToken ? "已保存在宿主，留空即沿用" : "只填 token，不填环境变量名"}
              onChange={(event) => setToken(event.target.value)}
            />
          </label>
        </>
      ) : (
        <>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">base_url</span>
            <input
              data-testid="provider-base-url"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={baseUrl}
              placeholder="http://127.0.0.1:8000/v1"
              onChange={(event) => setBaseUrl(event.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">model</span>
            <input
              data-testid="provider-model"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={model}
              placeholder="本地或中转端点的模型名"
              onChange={(event) => setModel(event.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">token（本地可留空）</span>
            <input
              data-testid="provider-token"
              type="password"
              autoComplete="off"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={token}
              placeholder={keepsToken ? "已保存在宿主，留空即沿用" : "本地端点没有密钥就留空"}
              onChange={(event) => setToken(event.target.value)}
            />
          </label>
        </>
      )}

      {onHostToken === undefined ? null : (
        <label className="block space-y-1">
          <span className="text-xs text-fg-secondary">宿主访问令牌</span>
          <input
            data-testid="provider-host-token"
            type="password"
            autoComplete="off"
            className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
            value={hostToken}
            placeholder="只在首次连接时填"
            onChange={(event) => setHostToken(event.target.value)}
          />
        </label>
      )}

      <div className="space-y-2">
        <button
          data-testid="provider-advanced-toggle"
          type="button"
          aria-expanded={advanced}
          aria-controls="provider-advanced"
          className="flex items-center gap-1 text-xs text-fg-secondary hover:text-fg"
          onClick={() => setAdvanced((open) => !open)}
        >
          <Icon
            name="chevron"
            size={16}
            className={`transition-transform duration-100 ${advanced ? "rotate-90" : ""}`}
          />
          高级
        </button>
        {advanced ? (
          <div id="provider-advanced" data-testid="provider-advanced" className="space-y-2">
            {mode === "preset" ? (
              <p className="text-xs text-fg-muted">
                base_url 写死为 {preset.base_url}（预设不带自定义端点）
              </p>
            ) : null}
            <label className="block space-y-1">
              <span className="text-xs text-fg-muted">proxy（空则直连）</span>
              <input
                data-testid="provider-proxy"
                className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs"
                value={proxy}
                onChange={(event) => setProxy(event.target.value)}
              />
            </label>
          </div>
        ) : null}
      </div>

      <p className="text-xs text-fg-muted">{TOKEN_HINT}</p>

      {error === null ? null : (
        <p data-testid="provider-error" className="text-xs text-red-400">
          {error}
        </p>
      )}

      <button
        data-testid="provider-submit"
        type="submit"
        disabled={busy}
        className="rounded bg-fg px-3 py-1 text-sm font-medium text-surface disabled:opacity-40"
      >
        {busy ? "保存中…" : submitLabel}
      </button>
    </form>
  );
}
