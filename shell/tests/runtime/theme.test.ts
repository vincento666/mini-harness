// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { applyTheme, watchSystemTheme } from "../../src/runtime/theme";

type Listener = () => void;

function stubMatchMedia(initialDark: boolean): { setDark: (dark: boolean) => void; listeners: Set<Listener> } {
  const state = { dark: initialDark };
  const listeners = new Set<Listener>();
  window.matchMedia = ((query: string) => ({
    matches: state.dark,
    media: query,
    addEventListener: (_event: string, listener: Listener) => listeners.add(listener),
    removeEventListener: (_event: string, listener: Listener) => listeners.delete(listener),
  })) as unknown as typeof window.matchMedia;
  return {
    listeners,
    setDark: (dark: boolean) => {
      state.dark = dark;
      listeners.forEach((listener) => listener());
    },
  };
}

describe("applyTheme", () => {
  beforeEach(() => {
    delete document.documentElement.dataset.theme;
    document.documentElement.style.colorScheme = "";
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("system 跟随 prefers-color-scheme，并同步 data-theme 与 color-scheme", () => {
    stubMatchMedia(true);
    expect(applyTheme("system")).toBe("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");

    stubMatchMedia(false);
    expect(applyTheme("system")).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.style.colorScheme).toBe("light");
  });

  it("显式 light/dark 不随系统变化", () => {
    stubMatchMedia(true);
    expect(applyTheme("light")).toBe("light");
    expect(applyTheme("dark")).toBe("dark");
  });

  it("系统配色变化触发监听，清理后不再触发", () => {
    const media = stubMatchMedia(false);
    const onChange = vi.fn();
    const stop = watchSystemTheme(onChange);
    media.setDark(true);
    expect(onChange).toHaveBeenCalledTimes(1);
    stop();
    media.setDark(false);
    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("matchMedia 缺失时按浅色", () => {
    // @ts-expect-error 模拟老环境
    window.matchMedia = undefined;
    expect(applyTheme("system")).toBe("light");
  });
});
