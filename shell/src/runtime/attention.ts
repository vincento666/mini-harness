import type { AttentionEvent } from "../core/notify";

export type PermissionState = "granted" | "denied" | "default" | "unsupported";

/** 浏览器是否支持 Notification；测试与非浏览器环境下不会抛。 */
function supported(): boolean {
  return typeof Notification !== "undefined";
}

export function notificationPermission(): PermissionState {
  if (!supported()) return "unsupported";
  return Notification.permission;
}

/** 只在用户手势的点击处理里调用；页面加载时不得调用。 */
export async function requestNotificationPermission(): Promise<PermissionState> {
  if (!supported()) return "unsupported";
  return Notification.requestPermission();
}

/** 页面是否在最前（可见且窗口聚焦）——只在「不在最前」时提醒。 */
export function pageIsOnTop(): boolean {
  if (typeof document === "undefined") return true;
  return !document.hidden && document.hasFocus();
}

export interface Notifier {
  notify(event: AttentionEvent): void;
}

export function createNotifier({ onClick }: { onClick: (sessionId: string) => void }): Notifier {
  return {
    notify(event) {
      if (notificationPermission() !== "granted") return;
      try {
        const notification = new Notification(event.title, {
          body: event.body,
          tag: event.tag,
        });
        notification.onclick = () => {
          window.focus();
          onClick(event.sessionId);
        };
      } catch {
        // 系统/企业策略拒绝投递时静默，通知不是会话的前置条件。
      }
    },
  };
}
