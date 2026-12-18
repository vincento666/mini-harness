// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../src/App";
import SessionCanvas from "../../src/components/SessionCanvas";
import SettingsPanel from "../../src/components/SettingsPanel";
import type { EventRecord } from "../../src/core/events";
import { DEFAULT_SETTINGS, loadSettings, saveSettings, type Settings } from "../../src/runtime/prefs";
import type { ProviderInput } from "../../src/runtime/types";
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
    useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS), providers: [] });
  });

  it("长期配置三组齐全；不再有宿主/会话状态组", () => {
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
    render(<SettingsPanel />);
    expect(screen.getByTestId("settings-providers")).toBeInTheDocument();
    expect(screen.getByTestId("settings-defaults")).toBeInTheDocument();
    expect(screen.getByTestId("settings-display")).toBeInTheDocument();
    expect(screen.getByTestId("settings-notifications")).toBeInTheDocument();
    expect(screen.queryByTestId("settings-host")).toBeNull();
    expect(screen.queryByTestId("settings-profiles")).toBeNull();
    expect(screen.queryByTestId("host-protocol")).toBeNull();
    expect(screen.queryByTestId("defaults-max-steps")).toBeNull();
    expect(screen.queryByTestId("defaults-window")).toBeNull();
    expect(screen.queryByTestId("defaults-reserve")).toBeNull();
  });

  it("主题切换只写 localStorage，不发请求", () => {
    const request = vi.fn();
    vi.stubGlobal("fetch", request);
    useAppStore.setState({ settings: settingsWith(), health: null });
    render(<SettingsPanel />);

    // 「对话流节点自动折叠」已退役：面板无开关，偏好键也不落盘。
    expect(screen.queryByTestId("display-auto-collapse")).toBeNull();
    expect(screen.queryByText(/自动折叠/)).toBeNull();

    fireEvent.change(screen.getByTestId("display-theme"), { target: { value: "dark" } });
    expect(useAppStore.getState().settings.display.theme).toBe("dark");
    expect(localStorage.getItem("shell:settings:1")).toContain('"theme":"dark"');
    expect(localStorage.getItem("shell:settings:1")).not.toContain("autoCollapse");
    expect(request).not.toHaveBeenCalled();
  });

  it("联网权限是胶囊开关：默认开启，关闭后提示无法联网并持久化进新会话默认值", () => {
    useAppStore.setState({ settings: settingsWith(), health: null });
    render(<SettingsPanel />);

    fireEvent.click(screen.getByTestId("settings-tab-approval"));
    const toggle = screen.getByTestId("defaults-network-access");
    expect(toggle).toHaveAttribute("role", "switch");
    expect(toggle).toHaveAttribute("aria-checked", "true");
    expect(screen.getByTestId("network-access-hint")).toHaveTextContent("工具可访问网络");

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-checked", "false");
    expect(screen.getByTestId("network-access-hint")).toHaveTextContent("工具将无法联网");
    expect(useAppStore.getState().settings.defaults.network_access).toBe(false);
    expect(localStorage.getItem("shell:settings:1")).toContain('"network_access":false');
  });

  it("provider 列表替代旧的档案编辑器：没有 window / reserve 输入，只留添加入口", () => {
    useAppStore.setState({ settings: settingsWith() });
    render(<SettingsPanel />);

    expect(screen.queryByTestId("profile-window")).toBeNull();
    expect(screen.queryByTestId("profile-reserve")).toBeNull();
    expect(screen.getByTestId("provider-add")).toBeInTheDocument();
  });

  it("provider 只读展示 has_token，不暴露环境变量名；编辑后才出现 token 输入", () => {
    const removeProvider = vi.fn(async () => true);
    const useProvider = vi.fn(async () => null);
    useAppStore.setState({
      settings: settingsWith(),
      providers: [
        {
          id: "p-1",
          mode: "preset",
          preset: "deepseek",
          provider: "deepseek",
          base_url: "https://api.deepseek.com",
          model: "deepseek-chat",
          proxy: "",
          has_token: true,
          default: true,
        },
      ],
      providersError: null,
      removeProvider,
      useProvider,
    });
    render(<SettingsPanel />);

    expect(screen.getByTestId("provider-row")).toBeInTheDocument();
    const rowIcon = screen
      .getByTestId("provider-row")
      .querySelector('[data-testid="provider-icon"]');
    expect(rowIcon).toHaveAttribute("data-brand", "deepseek");
    expect(rowIcon).toHaveAttribute("data-kind", "brand");
    expect(screen.getByTestId("provider-token-state")).toHaveTextContent("已保存密钥");
    expect(screen.queryByTestId("profile-api-key-env")).toBeNull();
    expect(document.querySelectorAll('input[type="password"]')).toHaveLength(0);
    expect(screen.queryByText(/api_key_env/)).toBeNull();

    fireEvent.click(screen.getByTestId("provider-edit"));
    expect(
      screen.getByTestId("provider-form-head").querySelector('[data-testid="provider-icon"]'),
    ).toHaveAttribute("data-brand", "deepseek");
    expect(screen.getByTestId("provider-token")).toHaveAttribute("type", "password");
    expect(screen.getByTestId("provider-token")).toHaveAttribute(
      "placeholder",
      "已保存密钥，留空则继续使用",
    );

    fireEvent.click(screen.getByTestId("provider-delete"));
    expect(removeProvider).toHaveBeenCalledWith("p-1");
  });

  it("设置里的 provider 编辑：视觉开关读出已保存值，改动随保存提交", async () => {
    const provider = {
      id: "p-1",
      mode: "preset" as const,
      preset: "openai",
      provider: "openai",
      base_url: "https://api.openai.com/v1",
      model: "gpt-4o-mini",
      proxy: "",
      has_token: true,
      default: true,
      vision: true,
    };
    const saveProvider = vi.fn(async (_input: ProviderInput) => provider);
    const fetchProviderModels = vi.fn(async () => null);
    useAppStore.setState({
      settings: settingsWith(),
      providers: [provider],
      providersError: null,
      saveProvider,
      fetchProviderModels,
    });
    render(<SettingsPanel />);

    fireEvent.click(screen.getByTestId("provider-edit"));
    const vision = screen.getByTestId("provider-vision");
    expect(vision).toBeChecked();

    fireEvent.click(vision);
    expect(vision).not.toBeChecked();
    fireEvent.click(screen.getByTestId("provider-submit"));

    await waitFor(() => expect(saveProvider).toHaveBeenCalled());
    expect(saveProvider.mock.calls[0]?.[0]).toMatchObject({ id: "p-1", vision: false });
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
      render(<SettingsPanel />);
      expect(screen.getByTestId("settings-notifications")).toBeInTheDocument();
      expect(screen.getByTestId("notifications-enabled")).toBeChecked();
      expect(screen.getByTestId("notifications-permission")).toHaveTextContent("待授权");
      expect(screen.getByTestId("notifications-request")).toBeInTheDocument();
      expect(requestPermission).not.toHaveBeenCalled();
    });

    it("点请求权限后显示已允许", async () => {
      stubNotification("default", "granted");
      useAppStore.setState({ settings: settingsWith() });
      render(<SettingsPanel />);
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
      render(<SettingsPanel />);
      expect(screen.getByTestId("notifications-enabled")).not.toBeChecked();
      expect(screen.getByTestId("notifications-permission")).toHaveTextContent("已被浏览器拒绝");
      expect(loadSettings().notifications.enabled).toBe(true);
    });

    it("权限被拒时点击开关不会把通知写为开启", () => {
      stubNotification("denied");
      const stored = { ...settingsWith(), notifications: { enabled: false } };
      saveSettings(stored);
      useAppStore.setState({ settings: stored });
      render(<SettingsPanel />);
      const checkbox = screen.getByTestId("notifications-enabled");
      expect(checkbox).not.toBeChecked();
      fireEvent.click(checkbox);
      expect(useAppStore.getState().settings.notifications.enabled).toBe(false);
      expect(loadSettings().notifications.enabled).toBe(false);
    });

    it("关闭通知只写 localStorage，不发请求", () => {
      stubNotification("granted");
      useAppStore.setState({ settings: settingsWith() });
      render(<SettingsPanel />);
      fireEvent.click(screen.getByTestId("notifications-enabled"));
      expect(useAppStore.getState().settings.notifications.enabled).toBe(false);
      expect(localStorage.getItem("shell:settings:1")).toContain('"notifications":{"enabled":false}');
    });
  });
});

describe("画布折叠", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS), currentSessionId: null });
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
    // 轮标题默认收起；直接点标题文字本身（唯一的可点区域）。
    const head = screen.getByTestId("turn-title-button");
    expect(head.tagName).toBe("BUTTON");
    act(() => {
      fireEvent.click(head);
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

  it("设置里的默认工作目录也能用原生目录选择器（UAT-B2）", async () => {
    const pickDirectory = vi.fn(() => Promise.resolve("/home/u/projects/demo"));
    (window as unknown as { minihnsDesktop?: unknown }).minihnsDesktop = { pickDirectory };
    useAppStore.setState({ settings: settingsWith(), health: null });
    try {
      render(<SettingsPanel />);
      fireEvent.click(screen.getByTestId("defaults-workspace-pick"));
      await waitFor(() =>
        expect(screen.getByTestId("defaults-workspace")).toHaveValue(
          "/home/u/projects/demo",
        ),
      );
      expect(pickDirectory).toHaveBeenCalledTimes(1);
    } finally {
      delete (window as unknown as { minihnsDesktop?: unknown }).minihnsDesktop;
    }

    // 浏览器里没有桥：只保留手填输入框。
    cleanup();
    render(<SettingsPanel />);
    expect(screen.queryByTestId("defaults-workspace-pick")).toBeNull();
    expect(screen.getByTestId("defaults-workspace")).toBeInTheDocument();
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
