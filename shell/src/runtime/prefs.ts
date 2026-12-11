/** 本地偏好的唯一持久化边界；`stores` 只调这里，不直接碰 localStorage。 */

export type RightRailTab = "file" | "changes" | "artifact" | "tool";

export interface RightRailPrefs {
  open: boolean;
  tab: RightRailTab;
}

const SCHEMA = 1;
const DEFAULT: RightRailPrefs = { open: false, tab: "file" };
const TABS: RightRailTab[] = ["file", "changes", "artifact", "tool"];

function storageKey(sessionId: string): string {
  return `shell:rightRail:${sessionId}:${SCHEMA}`;
}

function isTab(value: unknown): value is RightRailTab {
  return typeof value === "string" && (TABS as string[]).includes(value);
}

export function loadRightRail(sessionId: string): RightRailPrefs {
  try {
    const raw = localStorage.getItem(storageKey(sessionId));
    if (raw === null) return { ...DEFAULT };
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null) return { ...DEFAULT };
    const record = parsed as Record<string, unknown>;
    return {
      open: record.open === true,
      tab: isTab(record.tab) ? record.tab : DEFAULT.tab,
    };
  } catch {
    return { ...DEFAULT };
  }
}

export function saveRightRail(sessionId: string, prefs: RightRailPrefs): void {
  try {
    localStorage.setItem(storageKey(sessionId), JSON.stringify({ open: prefs.open, tab: prefs.tab }));
  } catch {
    // 持久化失败不影响交互。
  }
}

export type Preset = "standard" | "readonly" | "full";
export type ThemePreference = "system" | "light" | "dark";

export interface Profile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  proxy: string;
}

export interface SettingsDefaults {
  preset: Preset;
  max_steps?: number;
  window?: number;
  reserve?: number;
  workspace?: string;
}

export interface SettingsDisplay {
  autoCollapse: boolean;
  theme: ThemePreference;
  /** 调试：在围栏卡上露出原始状态码；默认关闭，人话才是正文。 */
  showCodes: boolean;
}

export interface Settings {
  profiles: Profile[];
  defaults: SettingsDefaults;
  display: SettingsDisplay;
}

export const DEFAULT_SETTINGS: Settings = {
  profiles: [],
  defaults: { preset: "standard" },
  display: { autoCollapse: true, theme: "system", showCodes: false },
};

const SETTINGS_KEY = `shell:settings:${SCHEMA}`;
const PRESETS: Preset[] = ["standard", "readonly", "full"];
const THEMES: ThemePreference[] = ["system", "light", "dark"];

function text(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function positiveInt(value: unknown): number | undefined {
  return typeof value === "number" && Number.isInteger(value) && value > 0 ? value : undefined;
}

function profileOf(value: unknown): Profile | null {
  if (typeof value !== "object" || value === null) return null;
  const record = value as Record<string, unknown>;
  const name = text(record.name);
  if (name === "") return null;
  return {
    name,
    provider: text(record.provider),
    model: text(record.model),
    base_url: text(record.base_url),
    api_key_env: text(record.api_key_env),
    proxy: text(record.proxy),
  };
}

function defaultsOf(value: unknown): SettingsDefaults {
  const record = typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
  const preset = typeof record.preset === "string" && (PRESETS as string[]).includes(record.preset)
    ? (record.preset as Preset)
    : "standard";
  const defaults: SettingsDefaults = { preset };
  const maxSteps = positiveInt(record.max_steps);
  const window = positiveInt(record.window);
  const reserve = positiveInt(record.reserve);
  if (maxSteps !== undefined) defaults.max_steps = maxSteps;
  if (window !== undefined) defaults.window = window;
  if (reserve !== undefined) defaults.reserve = reserve;
  if (typeof record.workspace === "string" && record.workspace !== "") defaults.workspace = record.workspace;
  return defaults;
}

function displayOf(value: unknown): SettingsDisplay {
  const record = typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
  const theme = typeof record.theme === "string" && (THEMES as string[]).includes(record.theme)
    ? (record.theme as ThemePreference)
    : "system";
  return {
    autoCollapse: record.autoCollapse !== false,
    theme,
    showCodes: record.showCodes === true,
  };
}

export function loadSettings(): Settings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (raw === null) return structuredClone(DEFAULT_SETTINGS);
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null) return structuredClone(DEFAULT_SETTINGS);
    const record = parsed as Record<string, unknown>;
    const profiles = Array.isArray(record.profiles)
      ? record.profiles.map(profileOf).filter((profile): profile is Profile => profile !== null)
      : [];
    return { profiles, defaults: defaultsOf(record.defaults), display: displayOf(record.display) };
  } catch {
    return structuredClone(DEFAULT_SETTINGS);
  }
}

export function saveSettings(settings: Settings): void {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch {
    // 持久化失败不影响交互。
  }
}
