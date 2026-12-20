/** 渲染进程的更新桥：只存在桌面壳里（preload 注入），浏览器打开时返回 null。 */

export type UpdatePhase =
  | "idle"
  | "checking"
  | "available"
  | "downloading"
  | "downloaded"
  | "installing"
  | "up-to-date"
  | "error"
  | "unsupported";

export interface UpdaterState {
  phase: UpdatePhase;
  currentVersion: string;
  version: string | null;
  percent: number;
  transferred: number;
  total: number;
  message: string | null;
  canCheck: boolean;
  canInstall: boolean;
  unsupportedReason: string | null;
  /** macOS 降级通道：只下载 dmg，由用户手动覆盖安装。 */
  manual: boolean;
  filePath: string | null;
}

export interface UpdaterBridge {
  state(): Promise<UpdaterState | null>;
  check(): Promise<UpdaterState | null>;
  /** 用户确认后才下载（主进程 autoDownload = false）。 */
  download(): Promise<boolean>;
  install(): Promise<boolean>;
  subscribe(listener: (state: UpdaterState) => void): () => void;
}

/** 手动下载入口：未签名内测包挂在 GitHub Releases。 */
export const DOWNLOAD_URL = "https://github.com/vincento666/mini-harness/releases";

export function updaterBridge(): UpdaterBridge | null {
  if (typeof window === "undefined") return null;
  const bridge = (window as unknown as { minihnsUpdater?: UpdaterBridge }).minihnsUpdater;
  return bridge ?? null;
}

/** 字节数转人话（进度副标题用）。 */
export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}
