/** 桌面壳的目录选择桥：只在 Electron 里由 preload 注入，浏览器打开时为 null。 */

export interface DesktopBridge {
  /** 原生目录选择器（跨平台统一）；取消返回 null。 */
  pickDirectory(): Promise<string | null>;
}

export function desktopBridge(): DesktopBridge | null {
  if (typeof window === "undefined") return null;
  const bridge = (window as unknown as { minihnsDesktop?: DesktopBridge }).minihnsDesktop;
  return bridge ?? null;
}
