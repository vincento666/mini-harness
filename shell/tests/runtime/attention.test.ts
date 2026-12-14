// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  createNotifier,
  notificationPermission,
  pageIsOnTop,
  requestNotificationPermission,
} from "../../src/runtime/attention";
import type { AttentionEvent } from "../../src/core/notify";

const event: AttentionEvent = {
  kind: "approval",
  key: "approval:call-1",
  tag: "s-1:approval",
  sessionId: "s-1",
  title: "我的会话",
  body: "需要审批：bash",
};

interface FakeNotification {
  title: string;
  options: NotificationOptions;
  onclick: (() => void) | null;
}

function stubNotification(permission: NotificationPermission, onConstruct?: () => void) {
  const created: FakeNotification[] = [];
  class Fake {
    static permission = permission;
    static requestPermission = vi.fn(async () => permission);
    title: string;
    options: NotificationOptions;
    onclick: (() => void) | null = null;
    constructor(title: string, options: NotificationOptions = {}) {
      onConstruct?.();
      this.title = title;
      this.options = options;
      created.push(this);
    }
  }
  vi.stubGlobal("Notification", Fake);
  return created;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("pageIsOnTop", () => {
  it("可见且聚焦时为真", () => {
    vi.spyOn(document, "hidden", "get").mockReturnValue(false);
    vi.spyOn(document, "hasFocus").mockReturnValue(true);
    expect(pageIsOnTop()).toBe(true);
  });

  it("标签页隐藏或窗口失焦时为假", () => {
    const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    vi.spyOn(document, "hasFocus").mockReturnValue(true);
    expect(pageIsOnTop()).toBe(false);
    hidden.mockReturnValue(false);
    vi.spyOn(document, "hasFocus").mockReturnValue(false);
    expect(pageIsOnTop()).toBe(false);
  });
});

describe("notificationPermission", () => {
  it("浏览器没有 Notification 时为 unsupported", () => {
    vi.stubGlobal("Notification", undefined);
    expect(notificationPermission()).toBe("unsupported");
  });

  it("原样返回浏览器权限", () => {
    stubNotification("denied");
    expect(notificationPermission()).toBe("denied");
  });
});

describe("requestNotificationPermission", () => {
  it("只在被调用时请求权限", async () => {
    const created = stubNotification("granted");
    const notification = Notification as unknown as { requestPermission: ReturnType<typeof vi.fn> };
    expect(notification.requestPermission).not.toHaveBeenCalled();
    await expect(requestNotificationPermission()).resolves.toBe("granted");
    expect(notification.requestPermission).toHaveBeenCalledTimes(1);
    expect(created).toHaveLength(0);
  });

  it("不支持时返回 unsupported 且不抛", async () => {
    vi.stubGlobal("Notification", undefined);
    await expect(requestNotificationPermission()).resolves.toBe("unsupported");
  });
});

describe("createNotifier", () => {
  it("未授权时静默、不构造通知", () => {
    const created = stubNotification("denied");
    const onClick = vi.fn();
    createNotifier({ onClick }).notify(event);
    expect(created).toHaveLength(0);
  });

  it("已授权时用 title/body/tag 构造通知", () => {
    const created = stubNotification("granted");
    createNotifier({ onClick: vi.fn() }).notify(event);
    expect(created).toHaveLength(1);
    expect(created[0].title).toBe("我的会话");
    expect(created[0].options).toMatchObject({ body: "需要审批：bash", tag: "s-1:approval" });
  });

  it("点击通知聚焦窗口并回调会话 id", () => {
    const created = stubNotification("granted");
    const focus = vi.spyOn(window, "focus").mockImplementation(() => {});
    const onClick = vi.fn();
    createNotifier({ onClick }).notify(event);
    created[0].onclick?.();
    expect(focus).toHaveBeenCalledTimes(1);
    expect(onClick).toHaveBeenCalledWith("s-1");
  });

  it("构造被系统拒绝时静默，后续通知仍可发出", () => {
    let attempts = 0;
    const created = stubNotification("granted", () => {
      attempts += 1;
      if (attempts === 1) throw new Error("blocked");
    });
    const notifier = createNotifier({ onClick: vi.fn() });
    expect(() => notifier.notify(event)).not.toThrow();
    notifier.notify({ ...event, tag: "s-1:question", kind: "question" });
    expect(created).toHaveLength(1);
  });
});
