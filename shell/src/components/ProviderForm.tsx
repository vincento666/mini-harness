/** 启动引导与设置共用的模型服务表单：预设（只填 token）/ 自定义两套互斥模式。
 *
 * token 只经请求发给宿主：这里不写 localStorage、不回显、不拼进 URL。
 */
import { useState, type FormEvent } from "react";
import {
  PROVIDER_PRESETS,
  presetByKey,
  presetVision,
  providerVision,
} from "../core/provider-presets";
import type { ProviderInput, ProviderView } from "../runtime/types";
import { useAppStore } from "../stores/app";
import Icon from "./icons";
import ProviderIcon from "./ProviderIcon";

type Mode = "preset" | "custom";

interface Props {
  /** 编辑已有 provider 时传它；token 不回显，留空即沿用宿主里的旧值。 */
  provider?: ProviderView;
  submitLabel: string;
  /** 设置里保存不改变默认 provider；启动引导里保存即设为默认。 */
  makeDefault?: boolean;
  /** 首开还没有宿主访问令牌时传它：先拿到身份，再保存 provider。 */
  onHostToken?: (token: string) => Promise<boolean>;
  /** 有次要动作时（如启动引导的「稍后」）与主按钮排在同一行。 */
  onSkip?: () => void;
  /** 首次启动用预设卡（图标 + 名字）；设置里保持紧凑下拉。 */
  presetCards?: boolean;
  onDone: (provider: ProviderView) => void;
}

const TOKEN_HINT = "密钥只用于连接模型服务，保存后不会在页面上显示。";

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
  onSkip,
  presetCards = false,
  onDone,
}: Props) {
  const saveProvider = useAppStore((state) => state.saveProvider);
  const fetchProviderModels = useAppStore((state) => state.fetchProviderModels);
  const useProvider = useAppStore((state) => state.useProvider);
  const savedVision = useAppStore((state) => state.settings.providerVision);

  const [mode, setMode] = useState<Mode>(provider?.mode ?? "preset");
  const [presetKey, setPresetKey] = useState(
    provider?.preset ? provider.preset : PROVIDER_PRESETS[0]!.key,
  );
  const [baseUrl, setBaseUrl] = useState(provider?.base_url ?? "");
  const [model, setModel] = useState(provider?.model ?? "");
  const [token, setToken] = useState("");
  const [proxy, setProxy] = useState(provider?.proxy ?? "");
  // 视觉默认按模型能力给（预设各有默认值），编辑已有 provider 时优先读已保存的勾选。
  const [vision, setVision] = useState(() =>
    provider === undefined
      ? presetVision(PROVIDER_PRESETS[0]!.key)
      : providerVision(provider, savedVision),
  );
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

  function choosePreset(key: string) {
    setPresetKey(key);
    // 换预设等于换端点：上一个预设的 token 不能留在输入框里。
    setToken("");
    // 视觉默认跟着预设的模型能力走，人还可以再改。
    setVision(presetVision(key));
    setError(null);
  }

  function switchMode(next: Mode) {
    if (next === mode) return;
    setMode(next);
    setError(null);
    // 两套模式互斥：切过去就把另一侧填过的东西清空。
    setToken("");
    setBaseUrl("");
    setModel("");
    // 自定义端点不知道能力，默认关；切回预设跟随预设默认。
    setVision(next === "preset" ? presetVision(presetKey) : false);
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
        vision,
      };
    }
    return {
      id: saved?.id,
      mode,
      base_url: baseUrl.trim(),
      model: modelName,
      token: token.trim() === "" ? undefined : token.trim(),
      proxy: proxy.trim() === "" ? undefined : proxy.trim(),
      vision,
    };
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (mode === "preset" && token.trim() === "" && !keepsToken) {
      setError("请填写 API Key：用于拉取模型列表并开始对话");
      return;
    }
    if (mode === "custom" && (baseUrl.trim() === "" || model.trim() === "")) {
      setError("请填写服务地址与模型名（本地服务没有密钥可留空）");
      return;
    }
    setBusy(true);
    try {
      if (onHostToken !== undefined) {
        const accepted = await onHostToken(hostToken.trim());
        if (!accepted) {
          setError("访问令牌无效，请检查后重试");
          return;
        }
      }
      const created = await saveProvider(inputWith(model.trim()));
      if (created === null) {
        // 失败原因由 store 落进 providersError；这里读最新值，别用渲染时的旧闭包。
        setError(readableError(useAppStore.getState().providersError, "保存失败，请重试"));
        return;
      }
      setSaved(created);
      const listed = await fetchProviderModels(created.id);
      const listedModels =
        listed === null ? (created.model === "" ? [] : [created.model]) : listed.models;
      setModels(listedModels);
      setSource(listed?.source ?? "static");
      const rawDetail =
        listed?.detail ?? (listed === null ? "暂时无法获取模型列表，已列出常用模型" : null);
      // 宿主的失败原因里带「已回落静态列表」这类实现说明；来源行已经讲过，界面只留原因。
      setDetail(rawDetail === null ? null : rawDetail.replace(/，?已回落静态列表/g, ""));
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
        setError(readableError(useAppStore.getState().providersError, "设为默认服务失败"));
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
              ? "已从模型服务获取模型列表"
              : "暂时无法获取模型列表，已列出常用模型，可直接保存"}
          </p>
          {detail === null ? null : (
            <p data-testid="provider-models-detail" className="text-xs text-amber-400">
              {detail}
            </p>
          )}
        </div>
        {models.length === 0 ? (
          <label className="block space-y-1">
            <span className="text-xs text-fg-muted">模型名</span>
            <input
              data-testid="provider-model-input"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={chosen}
              placeholder="手动填写模型名"
              onChange={(event) => setChosen(event.target.value)}
            />
          </label>
        ) : (
          <label className="block space-y-1">
            <span className="text-xs text-fg-muted">模型名</span>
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
      <div data-testid="provider-form-head" className="flex items-center gap-2">
        <ProviderIcon
          name={mode === "preset" ? preset.label : provider?.provider || baseUrl || "自定义服务"}
          preset={mode === "preset" ? presetKey : undefined}
        />
        <span className="text-xs text-fg-secondary">
          {mode === "preset" ? preset.label : "自定义服务"}
        </span>
      </div>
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
          {presetCards ? (
            <div
              data-testid="provider-preset-cards"
              role="radiogroup"
              aria-label="预设"
              className="grid grid-cols-3 gap-2"
            >
              {PROVIDER_PRESETS.map((item) => {
                const active = presetKey === item.key;
                return (
                  <button
                    key={item.key}
                    data-testid={`provider-preset-${item.key}`}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    data-active={active}
                    className={`flex items-center gap-2 rounded-lg border px-2 py-2 text-xs ${
                      active
                        ? "border-line-strong text-fg"
                        : "border-line text-fg-muted hover:text-fg"
                    }`}
                    onClick={() => choosePreset(item.key)}
                  >
                    <ProviderIcon name={item.label} preset={item.key} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>
          ) : (
            <label className="block space-y-1">
              <span className="text-xs text-fg-secondary">预设</span>
              <select
                data-testid="provider-preset"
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
          )}
          <p className="text-xs text-fg-muted" data-testid="provider-endpoint">
            将连接到 {preset.base_url}
          </p>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">API Key</span>
            <input
              data-testid="provider-token"
              type="password"
              autoComplete="off"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={token}
              placeholder={keepsToken ? "已保存密钥，留空则继续使用" : "填写服务商提供的 API Key"}
              onChange={(event) => setToken(event.target.value)}
            />
          </label>
        </>
      ) : (
        <>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">服务地址</span>
            <input
              data-testid="provider-base-url"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={baseUrl}
              placeholder="http://127.0.0.1:8000/v1"
              onChange={(event) => setBaseUrl(event.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">模型名</span>
            <input
              data-testid="provider-model"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={model}
              placeholder="例如 deepseek-chat"
              onChange={(event) => setModel(event.target.value)}
            />
          </label>
          <label className="block space-y-1">
            <span className="text-xs text-fg-secondary">API Key（本地可留空）</span>
            <input
              data-testid="provider-token"
              type="password"
              autoComplete="off"
              className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
              value={token}
              placeholder={keepsToken ? "已保存密钥，留空则继续使用" : "本地服务没有密钥可留空"}
              onChange={(event) => setToken(event.target.value)}
            />
          </label>
        </>
      )}

      <label className="flex items-start gap-2 text-xs text-fg-secondary">
        <input
          data-testid="provider-vision"
          type="checkbox"
          checked={vision}
          className="mt-0.5"
          onChange={(event) => setVision(event.target.checked)}
        />
        <span>
          视觉（可发送图片附件）
          <span className="block text-fg-muted">
            模型需支持图片输入；未勾选时添加图片会被拦截。
          </span>
        </span>
      </label>

      {onHostToken === undefined ? null : (
        <label className="block space-y-1">
          <span className="text-xs text-fg-secondary">访问令牌</span>
          <input
            data-testid="provider-host-token"
            type="password"
            autoComplete="off"
            className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-sm"
            value={hostToken}
            placeholder="启动服务时设置的访问令牌"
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
            <label className="block space-y-1">
              <span className="text-xs text-fg-muted">代理地址（留空则直连）</span>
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

      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2">
        <button
          data-testid="provider-submit"
          type="submit"
          disabled={busy}
          className="rounded bg-fg px-3 py-1 text-sm font-medium text-surface disabled:opacity-40"
        >
          {busy ? "保存中…" : submitLabel}
        </button>
        {onSkip === undefined ? null : (
          <button
            data-testid="start-skip"
            type="button"
            className="text-sm text-fg-secondary hover:text-fg"
            onClick={onSkip}
          >
            稍后
          </button>
        )}
      </div>
    </form>
  );
}
