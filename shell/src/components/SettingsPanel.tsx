import { useEffect, useState } from "react";
import type { Preset, Settings, ThemePreference } from "../runtime/prefs";
import {
  notificationPermission,
  requestNotificationPermission,
  type PermissionState,
} from "../runtime/attention";
import { presetByKey } from "../core/provider-presets";
import { useAppStore } from "../stores/app";
import ProviderForm from "./ProviderForm";

const PRESETS: Array<[Preset, string]> = [
  ["standard", "标准"],
  ["readonly", "只读"],
  ["full", "完全访问"],
];

const THEMES: Array<[ThemePreference, string]> = [
  ["system", "跟随系统"],
  ["light", "浅色"],
  ["dark", "深色"],
];

function Field({
  id,
  label,
  value,
  onChange,
  type = "text",
  placeholder,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
}) {
  return (
    <label className="block space-y-1">
      <span className="text-xs text-fg-muted">{label}</span>
      <input
        data-testid={id}
        type={type}
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded border border-line-strong bg-surface px-2 py-1 text-xs focus:border-line-strong"
      />
    </label>
  );
}

function providerTitle(mode: string, preset: string): string {
  return mode === "preset" ? presetByKey(preset).label : "自定义端点";
}

export default function SettingsPanel() {
  const settings = useAppStore((state) => state.settings);
  const updateSettings = useAppStore((state) => state.updateSettings);
  const providers = useAppStore((state) => state.providers);
  const providersError = useAppStore((state) => state.providersError);
  const removeProvider = useAppStore((state) => state.removeProvider);
  const useProvider = useAppStore((state) => state.useProvider);

  const save = (next: Settings): void => updateSettings(next);

  /** 正在编辑 / 新增的 provider：`"new"` 是新增，`null` 是都收起。 */
  const [editing, setEditing] = useState<string | "new" | null>(null);
  const [tab, setTab] = useState<"providers" | "defaults" | "approval">("providers");

  const [permission, setPermission] = useState<PermissionState>(() => notificationPermission());
  useEffect(() => {
    setPermission(notificationPermission());
  }, []);
  const notificationsOn =
    settings.notifications.enabled && permission !== "denied" && permission !== "unsupported";
  const permissionText =
    permission === "granted"
      ? "已允许"
      : permission === "denied"
        ? "已被浏览器拒绝"
        : permission === "unsupported"
          ? "不支持"
          : "待授权";

  const toggleNotifications = async (checked: boolean): Promise<void> => {
    if (!checked) {
      save({ ...settings, notifications: { enabled: false } });
      return;
    }
    const current = notificationPermission();
    const next = current === "default" ? await requestNotificationPermission() : current;
    setPermission(next);
    if (next === "granted") save({ ...settings, notifications: { enabled: true } });
  };

  const askForPermission = async (): Promise<void> => {
    const next = await requestNotificationPermission();
    setPermission(next);
    if (next === "granted") save({ ...settings, notifications: { enabled: true } });
  };

  return (
    <div data-testid="settings-panel" className="settings-panel text-fg-secondary">
      <div className="modal-head">
        <div>
          <h2 id="settings-title">设置</h2>
          <p>模型服务、工作目录与审批沙箱偏好</p>
        </div>
      </div>

      <div role="tablist" aria-label="设置分区" className="tabs">
        {(
          [
            ["providers", "模型服务"],
            ["defaults", "默认工作目录"],
            ["approval", "审批与沙箱"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="tab"
            id={`settings-tab-${value}`}
            data-testid={`settings-tab-${value}`}
            aria-selected={tab === value}
            aria-controls={`settings-panel-${value}`}
            className={`tab${tab === value ? " active" : ""}`}
            onClick={() => setTab(value)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="modal-body">
        <section
          role="tabpanel"
          id="settings-panel-providers"
          aria-labelledby="settings-tab-providers"
          hidden={tab !== "providers"}
          data-testid="settings-providers"
          className="tab-panel"
        >
          <div>
            <h3 className="section-title">模型服务</h3>
            <p className="section-desc">
              默认模型服务用于新会话；密钥保存后不再显示，编辑时留空则沿用已保存的密钥。
            </p>
          </div>
          {providers.map((provider) => (
            <div
              key={provider.id}
              data-testid="provider-row"
              className="space-y-2 rounded-xl bg-surface p-3 shadow-soft"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-fg">
                  {providerTitle(provider.mode, provider.preset)}
                </span>
                <span data-testid="provider-token-state" className="text-xs text-fg-muted">
                  {provider.has_token ? "已保存密钥" : "未填写密钥"}
                </span>
              </div>
              <p className="truncate text-xs text-fg-muted">
                {provider.base_url} · {provider.model === "" ? "未选模型" : provider.model}
              </p>
              <div className="flex items-center gap-2 text-xs">
                <button
                  data-testid="provider-default"
                  type="button"
                  data-active={provider.default}
                  className={`btn sm ${provider.default ? "secondary" : "ghost"}`}
                  onClick={() => void useProvider(provider.id)}
                >
                  {provider.default ? "默认" : "设为默认"}
                </button>
                <button
                  data-testid="provider-edit"
                  type="button"
                  className="btn ghost sm"
                  onClick={() => setEditing(editing === provider.id ? null : provider.id)}
                >
                  编辑
                </button>
                <button
                  data-testid="provider-delete"
                  type="button"
                  className="text-xs text-red-400"
                  onClick={() => {
                    if (editing === provider.id) setEditing(null);
                    void removeProvider(provider.id);
                  }}
                >
                  删除
                </button>
              </div>
              {editing === provider.id ? (
                <div className="pt-2">
                  <ProviderForm
                    provider={provider}
                    submitLabel="保存"
                    makeDefault={false}
                    onDone={() => setEditing(null)}
                  />
                </div>
              ) : null}
            </div>
          ))}
          {providersError === null ? null : (
            <p data-testid="providers-error" className="text-xs text-red-400">
              {providersError}
            </p>
          )}
          {editing === "new" ? (
            <div className="rounded-xl bg-surface p-3 shadow-soft">
              <ProviderForm submitLabel="保存" makeDefault={false} onDone={() => setEditing(null)} />
            </div>
          ) : (
            <button
              data-testid="provider-add"
              type="button"
              className="btn secondary"
              onClick={() => setEditing("new")}
            >
              添加模型服务
            </button>
          )}
        </section>

        <section
          role="tabpanel"
          id="settings-panel-defaults"
          aria-labelledby="settings-tab-defaults"
          hidden={tab !== "defaults"}
          data-testid="settings-defaults"
          className="tab-panel"
        >
          <div>
            <h3 className="section-title">默认工作目录</h3>
            <p className="section-desc">新会话默认在这里开工；留空则由宿主自动创建。</p>
          </div>
          <Field
            id="defaults-workspace"
            label="默认工作目录"
            placeholder="留空则自动创建"
            value={settings.defaults.workspace ?? ""}
            onChange={(value) => {
              const defaults = { ...settings.defaults };
              if (value === "") delete defaults.workspace;
              else defaults.workspace = value;
              save({ ...settings, defaults });
            }}
          />

          <section data-testid="settings-display" className="space-y-2">
            <h3 className="section-title">对话显示</h3>
            <label className="flex items-center gap-2 text-xs">
              <input
                data-testid="display-show-codes"
                type="checkbox"
                checked={settings.display.showCodes}
                onChange={(event) =>
                  save({
                    ...settings,
                    display: { ...settings.display, showCodes: event.target.checked },
                  })
                }
              />
              显示原始状态码（调试）
            </label>
            <label className="flex items-center justify-between gap-3 text-xs">
              <span className="text-fg-muted">主题</span>
              <select
                data-testid="display-theme"
                value={settings.display.theme}
                onChange={(event) =>
                  save({
                    ...settings,
                    display: { ...settings.display, theme: event.target.value as ThemePreference },
                  })
                }
                className="input w-40"
              >
                {THEMES.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          </section>
        </section>

        <section
          role="tabpanel"
          id="settings-panel-approval"
          aria-labelledby="settings-tab-approval"
          hidden={tab !== "approval"}
          data-testid="settings-approval"
          className="tab-panel"
        >
          <div>
            <h3 className="section-title">审批与沙箱</h3>
            <p className="section-desc">新会话的默认权限档；完全访问始终需要二次确认。</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map(([value, label]) => (
              <button
                key={value}
                data-testid={`defaults-preset-${value}`}
                type="button"
                data-active={settings.defaults.preset === value}
                className={`btn sm ${
                  settings.defaults.preset === value ? "secondary" : "ghost"
                }`}
                onClick={() => save({ ...settings, defaults: { ...settings.defaults, preset: value } })}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="notice">
            权限档默认是「询问」：工具调用逐次征求审批，沙箱限制在工作区内；完全访问默认关闭。
          </div>

          <section data-testid="settings-notifications" className="space-y-2">
            <h3 className="section-title">通知</h3>
            <label className="flex items-start gap-2 text-xs">
              <input
                data-testid="notifications-enabled"
                type="checkbox"
                checked={notificationsOn}
                onChange={(event) => void toggleNotifications(event.target.checked)}
                className="mt-0.5"
              />
              桌面通知（页面不在最前时提醒审批、问答与轮结束）
            </label>
            <div className="flex items-center gap-2 text-xs text-fg-muted">
              <span data-testid="notifications-permission">权限：{permissionText}</span>
              {permission === "default" ? (
                <button
                  data-testid="notifications-request"
                  type="button"
                  className="btn ghost sm"
                  onClick={() => void askForPermission()}
                >
                  请求权限
                </button>
              ) : null}
            </div>
            {permission === "denied" ? (
              <p className="hint">
                浏览器已拒绝通知；到站点设置里恢复权限后重新打开设置即可。
              </p>
            ) : null}
            {permission === "unsupported" ? (
              <p className="hint">当前浏览器不支持通知 API。</p>
            ) : null}
          </section>
        </section>
      </div>
    </div>
  );
}
