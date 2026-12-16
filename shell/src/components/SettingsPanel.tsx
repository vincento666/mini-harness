import { useEffect, useState } from "react";
import type { Preset, Profile, Settings, ThemePreference } from "../runtime/prefs";
import {
  notificationPermission,
  requestNotificationPermission,
  type PermissionState,
} from "../runtime/attention";
import { useAppStore } from "../stores/app";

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

export default function SettingsPanel() {
  const settings = useAppStore((state) => state.settings);
  const updateSettings = useAppStore((state) => state.updateSettings);

  const save = (next: Settings): void => updateSettings(next);

  const updateProfile = (index: number, patch: Partial<Profile>): void => {
    save({
      ...settings,
      profiles: settings.profiles.map((profile, at) =>
        at === index ? { ...profile, ...patch } : profile,
      ),
    });
  };

  const setProfileNumber = (index: number, key: "window" | "reserve", raw: string): void => {
    const profile = settings.profiles[index];
    if (profile === undefined) return;
    const parsed = Number(raw);
    if (raw.trim() !== "" && (!Number.isInteger(parsed) || parsed < 1)) return;
    save({
      ...settings,
      profiles: settings.profiles.map((item, at) => {
        if (at !== index) return item;
        const next = { ...item };
        if (raw.trim() === "") delete next[key];
        else next[key] = parsed;
        return next;
      }),
    });
  };

  const addProfile = (): void => {
    save({
      ...settings,
      profiles: [
        ...settings.profiles,
        { name: "新档案", provider: "", model: "", base_url: "", api_key_env: "", proxy: "" },
      ],
    });
  };

  const removeProfile = (index: number): void => {
    save({ ...settings, profiles: settings.profiles.filter((_profile, at) => at !== index) });
  };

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
    <div data-testid="settings-panel" className="space-y-4 text-fg-secondary">
      <h2 id="settings-title" className="text-sm font-medium">设置</h2>

      <section data-testid="settings-profiles" className="space-y-2">
        <h3 className="text-xs font-medium text-fg-secondary">模型服务</h3>
        <p className="text-xs text-fg-muted">第一条是默认 provider / 模型；新建会话时使用。</p>
        {settings.profiles.map((profile, index) => (
          <div
            key={`${profile.name}-${index}`}
            data-testid="profile-row"
            className="space-y-1 rounded border border-line p-2"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs text-fg-muted">档案 {index + 1}</span>
              <button
                data-testid="profile-remove"
                type="button"
                className="text-xs text-red-400"
                onClick={() => removeProfile(index)}
              >
                删除
              </button>
            </div>
            <Field id="profile-name" label="名称" value={profile.name} onChange={(value) => updateProfile(index, { name: value })} />
            <Field id="profile-provider" label="provider" value={profile.provider} onChange={(value) => updateProfile(index, { provider: value })} />
            <Field id="profile-model" label="model" value={profile.model} onChange={(value) => updateProfile(index, { model: value })} />
            <Field id="profile-base-url" label="base_url" value={profile.base_url} onChange={(value) => updateProfile(index, { base_url: value })} />
            <Field
              id="profile-api-key-env"
              label="api_key_env（只填变量名）"
              value={profile.api_key_env}
              onChange={(value) => updateProfile(index, { api_key_env: value })}
            />
            <Field id="profile-proxy" label="proxy" value={profile.proxy} onChange={(value) => updateProfile(index, { proxy: value })} />
            <Field
              id="profile-window"
              label="window（最大上下文）"
              value={profile.window === undefined ? "" : String(profile.window)}
              onChange={(value) => setProfileNumber(index, "window", value)}
            />
            <Field
              id="profile-reserve"
              label="reserve（保留预算）"
              value={profile.reserve === undefined ? "" : String(profile.reserve)}
              onChange={(value) => setProfileNumber(index, "reserve", value)}
            />
          </div>
        ))}
        <button
          data-testid="profile-add"
          type="button"
          className="rounded border border-line-strong px-2 py-1 text-xs text-fg-secondary"
          onClick={addProfile}
        >
          添加档案
        </button>
      </section>

      <section data-testid="settings-defaults" className="space-y-2">
        <h3 className="text-xs font-medium text-fg-secondary">新会话默认值</h3>
        <div className="flex gap-1">
          {PRESETS.map(([value, label]) => (
            <button
              key={value}
              data-testid={`defaults-preset-${value}`}
              type="button"
              data-active={settings.defaults.preset === value}
              className={`rounded border px-2 py-1 text-xs ${
                settings.defaults.preset === value
                  ? "border-line-strong text-fg"
                  : "border-line-strong text-fg-secondary"
              }`}
              onClick={() => save({ ...settings, defaults: { ...settings.defaults, preset: value } })}
            >
              {label}
            </button>
          ))}
        </div>
        <Field
          id="defaults-workspace"
          label="workspace"
          placeholder="空 = 宿主按会话自动生成"
          value={settings.defaults.workspace ?? ""}
          onChange={(value) => {
            const defaults = { ...settings.defaults };
            if (value === "") delete defaults.workspace;
            else defaults.workspace = value;
            save({ ...settings, defaults });
          }}
        />
      </section>

      <section data-testid="settings-display" className="space-y-2">
        <h3 className="text-xs font-medium text-fg-secondary">对话显示</h3>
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
        <label className="flex items-center gap-2 text-xs">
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
            className="rounded border border-line-strong bg-surface px-2 py-1 text-xs"
          >
            {THEMES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </section>

      <section data-testid="settings-notifications" className="space-y-2">
        <h3 className="text-xs font-medium text-fg-secondary">通知</h3>
        <label className="flex items-center gap-2 text-xs">
          <input
            data-testid="notifications-enabled"
            type="checkbox"
            checked={notificationsOn}
            onChange={(event) => void toggleNotifications(event.target.checked)}
          />
          桌面通知（页面不在最前时提醒审批、问答与轮结束）
        </label>
        <div className="flex items-center gap-2 text-xs text-fg-muted">
          <span data-testid="notifications-permission">权限：{permissionText}</span>
          {permission === "default" ? (
            <button
              data-testid="notifications-request"
              type="button"
              className="rounded border border-line-strong px-2 py-1 text-xs hover:border-line-strong"
              onClick={() => void askForPermission()}
            >
              请求权限
            </button>
          ) : null}
        </div>
        {permission === "denied" ? (
          <p className="text-xs text-fg-muted">
            浏览器已拒绝通知；到站点设置里恢复权限后重新打开设置即可。
          </p>
        ) : null}
        {permission === "unsupported" ? (
          <p className="text-xs text-fg-muted">当前浏览器不支持通知 API。</p>
        ) : null}
      </section>
    </div>
  );
}
