// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../src/App";
import NewSessionPanel from "../../src/components/NewSessionPanel";
import SessionCanvas from "../../src/components/SessionCanvas";
import SettingsPanel from "../../src/components/SettingsPanel";
import type { EventRecord } from "../../src/core/events";
import { DEFAULT_SETTINGS, loadSettings, saveSettings, type Settings } from "../../src/runtime/prefs";
import { useAppStore } from "../../src/stores/app";

function settingsWith(overrides: Partial<Settings> = {}): Settings {
  return {
    profiles: [
      {
        name: "验证端点 qwen",
        provider: "openrouter",
        model: "qwen/q",
        base_url: "https://openrouter.ai/api/v1",
        api_key_env: "OPENROUTER_API_KEY",
        proxy: "",
      },
    ],
    defaults: { preset: "readonly", max_steps: 8, window: 128000, reserve: 8192, workspace: "/w" },
    display: { theme: "system", showCodes: false },
    notifications: { enabled: true },
    ...overrides,
  };
}

function record(type: string, seq: number, payload: Record<string, unknown> = {}): EventRecord {
  return { schema_version: 2, type, session_id: "s-test", seq, ts: "2026-12-10T00:00:00Z", payload };
}

describe("SettingsPanel", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    vi.unstubAllGlobals();
    useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS) });
  });

  it("四组齐全；宿主状态缺字段为 —，approval_timeout_seconds=0 显示无限", () => {
    useAppStore.setState({
      settings: settingsWith(),
      health: {
        protocol: 1,
        features: ["http-stream"],
        capabilities: {
          allow_danger_full_access: false,
          allow_auto_approval: true,
          max_sessions: 4,
          queue_depth: 0,
          approval_timeout_seconds: 0,
        },
      },
    });
    render(<SettingsPanel onClose={() => {}} />);
    expect(screen.getByTestId("settings-profiles")).toBeInTheDocument();
    expect(screen.getByTestId("settings-defaults")).toBeInTheDocument();
    expect(screen.getByTestId("settings-display")).toBeInTheDocument();
    expect(screen.getByTestId("host-protocol")).toHaveTextContent("1");
    expect(screen.getByTestId("host-features")).toHaveTextContent("http-stream");
    expect(screen.getByTestId("host-approval-timeout")).toHaveTextContent("无限");
    expect(screen.getByTestId("host-max-sessions")).toHaveTextContent("4");
  });

  it("主题切换只写 localStorage，不发请求", () => {
    const request = vi.fn();
    vi.stubGlobal("fetch", request);
    useAppStore.setState({ settings: settingsWith(), health: null });
    render(<SettingsPanel onClose={() => {}} />);

    // 「对话流节点自动折叠」已退役：面板无开关，偏好键也不落盘。
    expect(screen.queryByTestId("display-auto-collapse")).toBeNull();
    expect(screen.queryByText(/自动折叠/)).toBeNull();

    fireEvent.change(screen.getByTestId("display-theme"), { target: { value: "dark" } });
    expect(useAppStore.getState().settings.display.theme).toBe("dark");
    expect(localStorage.getItem("shell:settings:1")).toContain('"theme":"dark"');
    expect(localStorage.getItem("shell:settings:1")).not.toContain("autoCollapse");
    expect(request).not.toHaveBeenCalled();
  });

  it("档案可填 window / reserve，空值与坏值不写入", () => {
    useAppStore.setState({ settings: settingsWith() });
    render(<SettingsPanel onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("profile-window"), { target: { value: "32000" } });
    expect(useAppStore.getState().settings.profiles[0]?.window).toBe(32000);
    fireEvent.change(screen.getByTestId("profile-reserve"), { target: { value: "2048" } });
    expect(useAppStore.getState().settings.profiles[0]?.reserve).toBe(2048);
    expect(localStorage.getItem("shell:settings:1")).toContain('"window":32000');

    fireEvent.change(screen.getByTestId("profile-window"), { target: { value: "0" } });
    expect(useAppStore.getState().settings.profiles[0]?.window).toBe(32000);
    fireEvent.change(screen.getByTestId("profile-window"), { target: { value: "" } });
    expect(useAppStore.getState().settings.profiles[0]?.window).toBeUndefined();
  });

  it("不存在密钥值输入控件，api_key_env 只接收变量名", () => {
    useAppStore.setState({ settings: settingsWith() });
    render(<SettingsPanel onClose={() => {}} />);
    const inputs = Array.from(document.querySelectorAll("input"));
    expect(inputs.some((input) => input.type === "password")).toBe(false);
    expect(screen.getByTestId("profile-api-key-env")).toHaveValue("OPENROUTER_API_KEY");
    expect(inputs.some((input) => /sk-/.test(input.value))).toBe(false);
  });

  describe("通知", () => {
    function stubNotification(permission: NotificationPermission, granted = permission) {
      const requestPermission = vi.fn(async () => granted);
      class Fake {
        static permission = permission;
        static requestPermission = requestPermission;
      }
      vi.stubGlobal("Notification", Fake);
      return requestPermission;
    }

    it("默认开启；权限未授予时显示待授权且加载时不请求权限", () => {
      const requestPermission = stubNotification("default");
      useAppStore.setState({ settings: settingsWith() });
      render(<SettingsPanel onClose={() => {}} />);
      expect(screen.getByTestId("settings-notifications")).toBeInTheDocument();
      expect(screen.getByTestId("notifications-enabled")).toBeChecked();
      expect(screen.getByTestId("notifications-permission")).toHaveTextContent("待授权");
      expect(screen.getByTestId("notifications-request")).toBeInTheDocument();
      expect(requestPermission).not.toHaveBeenCalled();
    });

    it("点请求权限后显示已允许", async () => {
      stubNotification("default", "granted");
      useAppStore.setState({ settings: settingsWith() });
      render(<SettingsPanel onClose={() => {}} />);
      await act(async () => {
        fireEvent.click(screen.getByTestId("notifications-request"));
      });
      expect(screen.getByTestId("notifications-permission")).toHaveTextContent("已允许");
      expect(screen.queryByTestId("notifications-request")).toBeNull();
    });

    it("权限被拒时开关显示为关，但不改写持久值", () => {
      stubNotification("denied");
      const stored = settingsWith();
      saveSettings(stored);
      useAppStore.setState({ settings: stored });
      render(<SettingsPanel onClose={() => {}} />);
      expect(screen.getByTestId("notifications-enabled")).not.toBeChecked();
      expect(screen.getByTestId("notifications-permission")).toHaveTextContent("已被浏览器拒绝");
      expect(loadSettings().notifications.enabled).toBe(true);
    });

    it("权限被拒时点击开关不会把通知写为开启", () => {
      stubNotification("denied");
      const stored = { ...settingsWith(), notifications: { enabled: false } };
      saveSettings(stored);
      useAppStore.setState({ settings: stored });
      render(<SettingsPanel onClose={() => {}} />);
      const checkbox = screen.getByTestId("notifications-enabled");
      expect(checkbox).not.toBeChecked();
      fireEvent.click(checkbox);
      expect(useAppStore.getState().settings.notifications.enabled).toBe(false);
      expect(loadSettings().notifications.enabled).toBe(false);
    });

    it("关闭通知只写 localStorage，不发请求", () => {
      stubNotification("granted");
      useAppStore.setState({ settings: settingsWith() });
      render(<SettingsPanel onClose={() => {}} />);
      fireEvent.click(screen.getByTestId("notifications-enabled"));
      expect(useAppStore.getState().settings.notifications.enabled).toBe(false);
      expect(localStorage.getItem("shell:settings:1")).toContain('"notifications":{"enabled":false}');
    });
  });
});

describe("新建面板预填与自动折叠", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS), currentSessionId: null });
  });

  it("无工作区时按全局默认 settings 预填", () => {
    useAppStore.setState({ settings: settingsWith() });
    render(<NewSessionPanel onClose={() => {}} />);
    expect(screen.getByTestId("field-provider")).toHaveValue("openrouter");
    expect(screen.getByTestId("field-model")).toHaveValue("qwen/q");
    expect(screen.getByTestId("field-base_url")).toHaveValue("https://openrouter.ai/api/v1");
    expect(screen.getByTestId("field-api_key_env")).toHaveValue("OPENROUTER_API_KEY");
    expect(screen.getByTestId("field-workspace")).toHaveValue("/w");
    expect(screen.getByTestId("field-window")).toHaveValue("128000");
    expect(screen.getByTestId("preset-readonly")).toHaveAttribute("data-active", "true");
  });

  it("画布按轮折叠，与设置里的显示偏好无关", () => {
    const records = [
      record("turn/start", 0),
      record("model/request", 1, { step_id: "s1" }),
      record("tool/call", 2, { step_id: "s1", tool_call_id: "c1", name: "read", arguments: { file_path: "a.ts" } }),
      record("model/response", 3, { step_id: "s1", blocks: [{ type: "text", text: "好" }] }),
      record("turn/end", 4, { steps: 1, tool_calls: 1 }),
    ];
    useAppStore.setState({
      currentSessionId: "s-test",
      projection: { lastSeq: 4, records, foldedTurns: 0 },
    });
    render(<SessionCanvas />);
    expect(screen.queryByTestId("tool-row")).toBeNull();
    expect(screen.getByTestId("turn-group")).toBeInTheDocument();

    act(() => {
      fireEvent.click(
        screen.getByTestId("turn-group").querySelector("button[aria-expanded]") as HTMLButtonElement,
      );
    });
    expect(screen.getByTestId("tool-row")).toBeInTheDocument();
  });
});

describe("App 主题施加", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    vi.unstubAllGlobals();
    useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS), phase: "checking" });
  });

  it("设置变化即时施加到根元素且不发请求", async () => {
    const request = vi.fn();
    vi.stubGlobal("fetch", request);
    useAppStore.setState({ settings: settingsWith({ display: { theme: "dark", showCodes: false } }) });
    render(<App />);
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("dark"));
    expect(document.documentElement.style.colorScheme).toBe("dark");

    act(() => {
      useAppStore.setState({ settings: settingsWith({ display: { theme: "light", showCodes: false } }) });
    });
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("light"));
    expect(request).not.toHaveBeenCalled();
  });
});
