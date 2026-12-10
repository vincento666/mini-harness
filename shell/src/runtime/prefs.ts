/** 右栏展开态与选中页的本地持久化；`stores` 只调这里，不直接碰 localStorage。 */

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
