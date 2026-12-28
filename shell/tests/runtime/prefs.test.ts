// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";
import { DEFAULT_SETTINGS, loadSettings, saveSettings } from "../../src/runtime/prefs";

const KEY = "shell:settings:1";

describe("settings prefs", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("缺键返回默认值", () => {
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);
  });

  it("default_provider_id 只存 id，不存 token", () => {
    saveSettings({ ...DEFAULT_SETTINGS, default_provider_id: "p-1" });
    expect(loadSettings().default_provider_id).toBe("p-1");
    const raw = localStorage.getItem(KEY) ?? "";
    expect(raw).toContain('"default_provider_id":"p-1"');
    expect(raw).not.toContain("token");
  });

  it("坏 JSON / 坏类型逐项回落", () => {
    localStorage.setItem(KEY, "{not json");
    expect(loadSettings()).toEqual(DEFAULT_SETTINGS);

    localStorage.setItem(
      KEY,
      JSON.stringify({
        profiles: [{ name: 1 }, { name: "ok", provider: "openrouter", model: "m", base_url: "", api_key_env: "K", proxy: "" }],
        defaults: { preset: "wild", max_steps: 1.5, window: -1, reserve: "x", workspace: 7 },
        display: { theme: "blue" },
      }),
    );
    const settings = loadSettings();
    expect(settings.profiles).toEqual([
      { name: "ok", provider: "openrouter", model: "m", base_url: "", api_key_env: "K", proxy: "" },
    ]);
    expect(settings.defaults).toEqual({ preset: "standard" });
    expect(settings.display).toEqual({ theme: "dark", showCodes: false });
  });

  it("合法值读写往返", () => {
    const settings = {
      profiles: [{ name: "qwen", provider: "openrouter", model: "qwen/q", base_url: "https://x", api_key_env: "OPENROUTER_API_KEY", proxy: "" }],
      defaults: { preset: "readonly" as const, max_steps: 8, window: 128000, reserve: 8192, workspace: "/w" },
      display: { theme: "dark" as const, showCodes: false },
      notifications: { enabled: true },
    };
    saveSettings(settings);
    expect(loadSettings()).toEqual(settings);
    // 「对话流节点自动折叠」已退役：偏好键不许再写进 localStorage。
    expect(localStorage.getItem(KEY)).not.toContain("autoCollapse");
  });

  it("通知默认开启；旧设置缺该键时回落开启且保留其它字段", () => {
    expect(DEFAULT_SETTINGS.notifications).toEqual({ enabled: true });
    localStorage.setItem(
      KEY,
      JSON.stringify({
        profiles: [],
        defaults: { preset: "readonly" },
        display: { theme: "dark", showCodes: true },
      }),
    );
    const settings = loadSettings();
    expect(settings.notifications).toEqual({ enabled: true });
    expect(settings.display).toEqual({ theme: "dark", showCodes: true });
    expect(settings.defaults.preset).toBe("readonly");
  });

  it("联网权限缺键即开启；显式关闭能持久化并读回", () => {
    expect("network_access" in loadSettings().defaults).toBe(false);
    saveSettings({
      ...DEFAULT_SETTINGS,
      defaults: { preset: "standard", network_access: false },
    });
    expect(loadSettings().defaults.network_access).toBe(false);

    localStorage.setItem(
      KEY,
      JSON.stringify({ defaults: { preset: "readonly", network_access: "no" } }),
    );
    expect("network_access" in loadSettings().defaults).toBe(false);
  });

  it("档案的 window / reserve 读写往返", () => {
    const settings = {
      profiles: [
        {
          name: "qwen",
          provider: "openrouter",
          model: "qwen/q",
          base_url: "https://x",
          api_key_env: "OPENROUTER_API_KEY",
          proxy: "",
          window: 32000,
          reserve: 2048,
        },
      ],
      defaults: { preset: "standard" as const },
      display: { theme: "system" as const, showCodes: false },
      notifications: { enabled: true },
    };
    saveSettings(settings);
    expect(loadSettings()).toEqual(settings);
  });

  it("档案里的坏窗口丢弃该键，其余字段保留", () => {
    const base = {
      provider: "deepseek",
      model: "deepseek-chat",
      base_url: "https://api.deepseek.com",
      api_key_env: "DEEPSEEK_API_KEY",
      proxy: "",
    };
    localStorage.setItem(
      KEY,
      JSON.stringify({
        profiles: [
          { name: "负窗口", ...base, window: -1, reserve: 100 },
          { name: "非整数", ...base, window: 1.5 },
          { name: "窗口不大于保留", ...base, window: 100, reserve: 200 },
          { name: "正常", ...base, window: 32000, reserve: 2048 },
        ],
      }),
    );
    const profiles = loadSettings().profiles;
    // 只有坏的那一项被丢弃，同一档案里合法的 `reserve` 保留。
    expect(profiles[0]).toEqual({ name: "负窗口", ...base, reserve: 100 });
    expect(profiles[1]).toEqual({ name: "非整数", ...base });
    expect(profiles[2]).toEqual({ name: "窗口不大于保留", ...base });
    expect(profiles[3]).toEqual({ name: "正常", ...base, window: 32000, reserve: 2048 });
  });

  it("通知坏值回落开启", () => {
    localStorage.setItem(KEY, JSON.stringify({ notifications: { enabled: "yes" } }));
    expect(loadSettings().notifications).toEqual({ enabled: true });
    localStorage.setItem(KEY, JSON.stringify({ notifications: { enabled: false } }));
    expect(loadSettings().notifications).toEqual({ enabled: false });
  });
});
