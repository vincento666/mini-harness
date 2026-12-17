/** 本地偏好的唯一持久化边界；`stores` 只调这里，不直接碰 localStorage。 */

import {
  normalizePath,
  type Workspace,
  type WorkspaceDefaults,
  type WorkspaceState,
} from "../core/workspaces";
import { LAYOUT_DEFAULT, parseLayout, type LayoutWidths } from "../core/layout";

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

const LAYOUT_KEY = `shell:layout:${SCHEMA}`;

/** 三栏宽度：全局一份，不随会话变。 */
export function loadLayout(): LayoutWidths {
  try {
    const raw = localStorage.getItem(LAYOUT_KEY);
    if (raw === null) return { ...LAYOUT_DEFAULT };
    return parseLayout(JSON.parse(raw));
  } catch {
    return { ...LAYOUT_DEFAULT };
  }
}

export function saveLayout(widths: LayoutWidths): void {
  try {
    localStorage.setItem(LAYOUT_KEY, JSON.stringify(widths));
  } catch {
    // 持久化失败不影响交互。
  }
}

export type Preset = "standard" | "readonly" | "full";export type ThemePreference = "system" | "light" | "dark";

export interface Profile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  proxy: string;
  /** 该模型的最大上下文；未填时沿用新建/切换时的会话当前值。 */
  window?: number;
  reserve?: number;
}

export interface SettingsDefaults {
  preset: Preset;
  max_steps?: number;
  window?: number;
  reserve?: number;
  workspace?: string;
  /** 工具联网权限：缺键即开启（旧设置与新会话的默认）。 */
  network_access?: boolean;
}

export interface SettingsDisplay {
  theme: ThemePreference;
  /** 调试：在围栏卡上露出原始状态码；默认关闭，人话才是正文。 */
  showCodes: boolean;
}

export interface SettingsNotifications {
  enabled: boolean;
}

export interface Settings {
  profiles: Profile[];
  /** 新建会话引用的宿主侧 provider id；provider 的 token 与端点都在宿主，不在这里。 */
  default_provider_id?: string;
  /** provider id → 视觉勾选：旧宿主不认 `vision` 字段时，壳侧仍要记住人的选择。 */
  providerVision?: Record<string, boolean>;
  defaults: SettingsDefaults;
  display: SettingsDisplay;
  notifications: SettingsNotifications;
}

export const DEFAULT_SETTINGS: Settings = {
  profiles: [],
  defaults: { preset: "standard" },
  display: { theme: "dark", showCodes: false },
  notifications: { enabled: true },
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
  const profile: Profile = {
    name,
    provider: text(record.provider),
    model: text(record.model),
    base_url: text(record.base_url),
    api_key_env: text(record.api_key_env),
    proxy: text(record.proxy),
  };
  // 坏窗口按缺省丢弃：非正整数，或两项都给时 `window <= reserve`（分不清哪一项错，两项都丢）。
  const window = positiveInt(record.window);
  const reserve = positiveInt(record.reserve);
  const ordered = window === undefined || reserve === undefined || window > reserve;
  if (window !== undefined && ordered) profile.window = window;
  if (reserve !== undefined && ordered) profile.reserve = reserve;
  return profile;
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
  if (typeof record.network_access === "boolean") defaults.network_access = record.network_access;
  return defaults;
}

function displayOf(value: unknown): SettingsDisplay {
  const record = typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
  const theme = typeof record.theme === "string" && (THEMES as string[]).includes(record.theme)
    ? (record.theme as ThemePreference)
    : "dark";
  return {
    theme,
    showCodes: record.showCodes === true,
  };
}

/** 通知缺省开启：旧设置缺该键或坏值都回落开，只有显式 `false` 才关闭。 */
function notificationsOf(value: unknown): SettingsNotifications {
  const record = typeof value === "object" && value !== null ? (value as Record<string, unknown>) : {};
  return { enabled: record.enabled !== false };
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
    const settings: Settings = {
      profiles,
      defaults: defaultsOf(record.defaults),
      display: displayOf(record.display),
      notifications: notificationsOf(record.notifications),
    };
    if (typeof record.default_provider_id === "string" && record.default_provider_id !== "") {
      settings.default_provider_id = record.default_provider_id;
    }
    const vision = record.providerVision;
    if (typeof vision === "object" && vision !== null && !Array.isArray(vision)) {
      const entries = Object.entries(vision as Record<string, unknown>).filter(
        (entry): entry is [string, boolean] => typeof entry[1] === "boolean",
      );
      if (entries.length > 0) settings.providerVision = Object.fromEntries(entries);
    }
    return settings;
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

const WORKSPACES_KEY = `shell:workspaces:${SCHEMA}`;

function workspaceDefaultsOf(value: unknown): WorkspaceDefaults | null {
  if (typeof value !== "object" || value === null) return null;
  const record = value as Record<string, unknown>;
  if (typeof record.preset !== "string" || !(PRESETS as string[]).includes(record.preset)) return null;
  const defaults: WorkspaceDefaults = { preset: record.preset as Preset };
  for (const key of ["profile", "provider", "model", "base_url", "api_key_env", "proxy", "fixture", "append_system_prompt"] as const) {
    const value = record[key];
    if (typeof value === "string" && value !== "") defaults[key] = value;
  }
  for (const key of ["max_steps", "window", "reserve"] as const) {
    const value = positiveInt(record[key]);
    if (value !== undefined) defaults[key] = value;
  }
  if (typeof record.network_access === "boolean") defaults.network_access = record.network_access;
  return defaults;
}

function workspaceOf(value: unknown): Workspace | null {
  if (typeof value !== "object" || value === null) return null;
  const record = value as Record<string, unknown>;
  const id = text(record.id);
  const path = normalizePath(text(record.path));
  if (id === "" || path === null) return null;
  const defaults = workspaceDefaultsOf(record.defaults);
  if (defaults === null) return null;
  return {
    id,
    path,
    title: text(record.title),
    defaults,
    createdAt: text(record.createdAt),
  };
}

/** 坏存储 → 空集合；逐条丢弃非法工作区，并修复 `order` 与失效的选中态。 */
export function loadWorkspaces(): WorkspaceState {
  const empty: WorkspaceState = { version: 1, workspaces: [], order: [] };
  try {
    const raw = localStorage.getItem(WORKSPACES_KEY);
    if (raw === null) return empty;
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null) return empty;
    const record = parsed as Record<string, unknown>;
    if (record.version !== 1) return empty;
    const workspaces = Array.isArray(record.workspaces)
      ? record.workspaces.map(workspaceOf).filter((item): item is Workspace => item !== null)
      : [];
    const ids = new Set(workspaces.map((item) => item.id));
    const rawOrder: unknown[] = Array.isArray(record.order) ? record.order : [];
    const declared = [
      ...new Set(
        rawOrder.filter((item): item is string => typeof item === "string" && ids.has(item)),
      ),
    ];
    const order = [
      ...declared,
      ...workspaces.map((item) => item.id).filter((id) => !declared.includes(id)),
    ];
    const selected = text(record.lastSelectedWorkspaceId);
    const state: WorkspaceState = { version: 1, workspaces, order };
    if (selected !== "" && ids.has(selected)) state.lastSelectedWorkspaceId = selected;
    return state;
  } catch {
    return empty;
  }
}

export function saveWorkspaces(state: WorkspaceState): void {
  try {
    localStorage.setItem(WORKSPACES_KEY, JSON.stringify(state));
  } catch {
    // 持久化失败不影响交互。
  }
}

const ARCHIVED_KEY = `shell:archived:${SCHEMA}`;

/**
 * 已归档会话：宿主没有归档字段（协议不动），这里只存壳侧标记；
 * 侧栏「筛选会话」按它过滤，归档动作在会话行菜单里。
 */
export function loadArchived(): string[] {
  try {
    const raw = localStorage.getItem(ARCHIVED_KEY);
    if (raw === null) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return [...new Set(parsed.filter((item): item is string => typeof item === "string" && item !== ""))];
  } catch {
    return [];
  }
}

export function saveArchived(ids: readonly string[]): void {
  try {
    localStorage.setItem(ARCHIVED_KEY, JSON.stringify(ids));
  } catch {
    // 持久化失败不影响交互。
  }
}
