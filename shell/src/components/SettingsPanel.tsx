import { useEffect, useState } from "react";
import type { Preset, Settings, ThemePreference } from "../runtime/prefs";
import {
  notificationPermission,
  requestNotificationPermission,
  type PermissionState,
} from "../runtime/attention";
import { presetByKey } from "../core/provider-presets";
import { normalizePath } from "../core/workspaces";
import { desktopBridge } from "../runtime/desktop";
import { useAppStore } from "../stores/app";
import Icon, { type IconName } from "./icons";
import ProviderForm from "./ProviderForm";
import ProviderIcon from "./ProviderIcon";
import SkillsSettings from "./SkillsSettings";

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

const TABS: Array<["providers" | "defaults" | "approval" | "skills", string, IconName]> = [
  ["providers", "模型服务", "brain"],
  ["defaults", "默认工作目录", "folder"],
  ["approval", "审批与沙箱", "shield"],
  ["skills", "技能", "file"],
];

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
  /** 桌面壳才有原生目录选择器；浏览器里保留手填（UAT-B2）。 */
  const picker = desktopBridge();

  /** 正在编辑 / 新增的 provider：`"new"` 是新增，`null` 是都收起。 */
  const [editing, setEditing] = useState<string | "new" | null>(null);
  const [tab, setTab] = useState<"providers" | "defaults" | "approval" | "skills">("providers");

  const [permission, setPermission] = useState<PermissionState>(() => notificationPermission());
  useEffect(() => {
    setPermission(notificationPermission());
  }, []);
  const notificationsOn =
    settings.notifications.enabled && permission !== "denied" && permission !== "unsupported";
  /** 联网权限缺键即开启（与宿主口径一致）。 */
  const networkOn = settings.defaults.network_access !== false;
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
    <div data-testid="settings-panel" className="settings-panel">
      <nav className="settings-nav" aria-label="设置分区">
        <h2 id="settings-title" className="settings-nav-title">
          设置
        </h2>
        <div role="tablist" aria-orientation="vertical" className="settings-tabs">
          {TABS.map(([value, label, icon]) => (
            <button
              key={value}
              type="button"
              role="tab"
              id={`settings-tab-${value}`}
              data-testid={`settings-tab-${value}`}
              aria-selected={tab === value}
              aria-controls={`settings-panel-${value}`}
              className={`settings-tab${tab === value ? " active" : ""}`}
              onClick={() => setTab(value)}
            >
              <Icon name={icon} size={16} />
              <span>{label}</span>
            </button>
          ))}
        </div>
      </nav>

      <div className="settings-content">
        <section
          role="tabpanel"
          id="settings-panel-providers"
          aria-labelledby="settings-tab-providers"
          hidden={tab !== "providers"}
          data-testid="settings-providers"
          className="tab-panel"
        >
          <header className="settings-section-head">
            <h3 className="section-title">模型</h3>
            <p className="section-desc">
              填入各提供商的 API 密钥即可使用其模型；密钥保存后不再显示，编辑时留空则沿用已保存的密钥。
            </p>
          </header>
          <div className="settings-list">
            {providers.map((provider) => (
              <div key={provider.id} data-testid="provider-row" className="settings-card">
                <div className="settings-card-head">
                  <span className="settings-card-title flex items-center gap-2">
                    <ProviderIcon
                      name={provider.mode === "preset" ? provider.preset : provider.base_url}
                      preset={provider.mode === "preset" ? provider.preset : undefined}
                    />
                    {providerTitle(provider.mode, provider.preset)}
                  </span>
                  <span
                    data-testid="provider-token-state"
                    className={`settings-card-meta${provider.has_token ? " ok" : ""}`}
                  >
                    {provider.has_token ? "已保存密钥" : "未填写密钥"}
                  </span>
                </div>
                <p className="settings-card-desc">
                  {provider.base_url} · {provider.model === "" ? "未选模型" : provider.model}
                </p>
                <div className="settings-card-actions">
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
                    className="settings-danger"
                    onClick={() => {
                      if (editing === provider.id) setEditing(null);
                      void removeProvider(provider.id);
                    }}
                  >
                    删除
                  </button>
                </div>
                {editing === provider.id ? (
                  <div className="settings-card-form">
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
              <div className="settings-card">
                <ProviderForm
                  submitLabel="保存"
                  makeDefault={false}
                  onDone={() => setEditing(null)}
                />
              </div>
            ) : (
              <button
                data-testid="provider-add"
                type="button"
                className="settings-add"
                onClick={() => setEditing("new")}
              >
                <Icon name="plus" size={14} />
                <span>添加模型服务</span>
              </button>
            )}
          </div>
        </section>

        <section
          role="tabpanel"
          id="settings-panel-defaults"
          aria-labelledby="settings-tab-defaults"
          hidden={tab !== "defaults"}
          data-testid="settings-defaults"
          className="tab-panel"
        >
          <header className="settings-section-head">
            <h3 className="section-title">通用设置</h3>
            <p className="section-desc">新会话默认在这里开工；留空则由宿主自动创建。</p>
          </header>
          <div className="settings-card">
            <label className="block space-y-1">
              <span className="text-xs text-fg-muted">默认工作目录</span>
              <div className="flex gap-1">
                <input
                  data-testid="defaults-workspace"
                  type="text"
                  value={settings.defaults.workspace ?? ""}
                  placeholder="留空则自动创建"
                  onChange={(event) => {
                    const defaults = { ...settings.defaults };
                    if (event.target.value === "") delete defaults.workspace;
                    else defaults.workspace = event.target.value;
                    save({ ...settings, defaults });
                  }}
                  className="settings-input min-w-0 flex-1"
                />
                {picker === null ? null : (
                  <button
                    data-testid="defaults-workspace-pick"
                    type="button"
                    className="btn ghost sm shrink-0"
                    onClick={() => {
                      void picker.pickDirectory().then((picked) => {
                        if (picked === null) return;
                        const path = normalizePath(picked);
                        if (path === null) return;
                        save({ ...settings, defaults: { ...settings.defaults, workspace: path } });
                      });
                    }}
                  >
                    选择目录…
                  </button>
                )}
              </div>
            </label>
          </div>

          <section data-testid="settings-display" className="settings-card space-y-2">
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
                className="settings-input w-40"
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
          <header className="settings-section-head">
            <h3 className="section-title">Agent 预设</h3>
            <p className="section-desc">新会话的默认权限档；完全访问始终需要二次确认。</p>
          </header>
          <div className="settings-card space-y-3">
            <div className="settings-presets">
              {PRESETS.map(([value, label]) => (
                <button
                  key={value}
                  data-testid={`defaults-preset-${value}`}
                  type="button"
                  data-active={settings.defaults.preset === value}
                  className={`btn sm ${
                    settings.defaults.preset === value ? "secondary" : "ghost"
                  }`}
                  onClick={() =>
                    save({ ...settings, defaults: { ...settings.defaults, preset: value } })
                  }
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="notice">
              权限档默认是「询问」：工具调用逐次征求审批，沙箱限制在工作区内；完全访问默认关闭。
            </div>
          </div>

          <section data-testid="settings-network" className="settings-card space-y-2">
            <h3 className="section-title">联网权限</h3>
            <div className="settings-switch-row">
              <span className="settings-switch-text">
                <span className="settings-switch-label">允许联网</span>
                <span
                  data-testid="network-access-hint"
                  className="settings-switch-hint"
                >
                  {networkOn ? "工具可访问网络" : "工具将无法联网"}
                </span>
              </span>
              <button
                type="button"
                role="switch"
                aria-checked={networkOn}
                aria-label="允许联网"
                data-testid="defaults-network-access"
                className="capsule-switch"
                onClick={() =>
                  save({
                    ...settings,
                    defaults: { ...settings.defaults, network_access: !networkOn },
                  })
                }
              >
                <span className="capsule-knob" aria-hidden="true" />
              </button>
            </div>
          </section>

          <section data-testid="settings-notifications" className="settings-card space-y-2">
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

        <section
          role="tabpanel"
          id="settings-panel-skills"
          aria-labelledby="settings-tab-skills"
          hidden={tab !== "skills"}
          data-testid="settings-skills"
          className="tab-panel"
        >
          <SkillsSettings active={tab === "skills"} />
        </section>
      </div>
    </div>
  );
}
