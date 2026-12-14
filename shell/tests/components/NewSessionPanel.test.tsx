// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import NewSessionPanel from "../../src/components/NewSessionPanel";
import type { Workspace } from "../../src/core/workspaces";
import { DEFAULT_SETTINGS, type Settings } from "../../src/runtime/prefs";
import { useAppStore } from "../../src/stores/app";

const spies = vi.hoisted(() => ({
  requestCreateSession: vi.fn(),
  listSessions: vi.fn(),
  listCommands: vi.fn(),
  loadSnapshot: vi.fn(),
  connectLiveSession: vi.fn(),
  replayHistory: vi.fn(),
}));

vi.mock("../../src/runtime/controller", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../src/runtime/controller")>();
  return { ...actual, ...spies };
});

function settingsWith(overrides: Partial<Settings> = {}): Settings {
  return {
    profiles: [
      {
        name: "默认",
        provider: "openrouter",
        model: "qwen/q",
        base_url: "https://openrouter.ai/api/v1",
        api_key_env: "OPENROUTER_API_KEY",
        proxy: "",
      },
    ],
    defaults: { preset: "standard", max_steps: 8, workspace: "/w/global" },
    display: { theme: "system", showCodes: false },
    notifications: { enabled: true },
    ...overrides,
  };
}

function workspace(overrides: Partial<Workspace> = {}): Workspace {
  return {
    id: "w1",
    path: "/w/a",
    title: "A",
    defaults: { preset: "readonly", provider: "mock", fixture: "a.json", max_steps: 3 },
    createdAt: "2026-12-13T00:00:00.000Z",
    ...overrides,
  };
}

function seedWorkspace(): void {
  useAppStore.setState({
    workspaceState: { version: 1, workspaces: [workspace()], order: ["w1"] },
    selectedWorkspaceId: "w1",
    workspaceErrors: {},
    settings: settingsWith(),
    health: { protocol: 1 },
  });
}

beforeEach(() => {
  localStorage.clear();
  spies.requestCreateSession.mockReset().mockResolvedValue({ session_id: "s1", cursor: 0 });
  spies.listSessions.mockReset().mockResolvedValue([]);
  spies.listCommands.mockReset().mockResolvedValue({ commands: [] });
  spies.loadSnapshot.mockReset().mockResolvedValue(null);
  spies.connectLiveSession.mockReset().mockResolvedValue(undefined);
});

afterEach(() => {
  cleanup();
  useAppStore.setState({
    workspaceState: { version: 1, workspaces: [], order: [] },
    selectedWorkspaceId: null,
    workspaceErrors: {},
    settings: structuredClone(DEFAULT_SETTINGS),
    health: null,
    currentSessionId: null,
  });
});

describe("NewSessionPanel", () => {
  it("高级设置默认折叠", () => {
    seedWorkspace();
    render(<NewSessionPanel onClose={() => {}} />);
    const details = screen.getByText("高级").closest("details");
    expect(details?.open).toBe(false);
  });

  it("按目标工作区默认值预填，并显示「将使用」", () => {
    seedWorkspace();
    render(<NewSessionPanel onClose={() => {}} />);

    expect(screen.getByTestId("field-provider")).toHaveValue("mock");
    expect(screen.getByTestId("field-fixture")).toHaveValue("a.json");
    expect(screen.getByTestId("field-workspace")).toHaveValue("/w/a");
    expect(screen.getByTestId("field-max_steps")).toHaveValue("3");
    expect(screen.getByTestId("preset-readonly")).toHaveAttribute("data-active", "true");
    expect(screen.getByTestId("target-summary")).toHaveTextContent("A");
  });

  it("没有目标工作区时回落全局默认 Settings", () => {
    useAppStore.setState({ settings: settingsWith(), health: { protocol: 1 }, selectedWorkspaceId: null });
    render(<NewSessionPanel onClose={() => {}} />);

    expect(screen.getByTestId("field-provider")).toHaveValue("openrouter");
    expect(screen.getByTestId("field-workspace")).toHaveValue("/w/global");
    expect(screen.getByTestId("field-max_steps")).toHaveValue("8");
    expect(screen.getByTestId("target-summary")).toHaveTextContent("未分组");
  });

  it("提交 body 含工作区字段，覆盖值不写回工作区", async () => {
    seedWorkspace();
    render(<NewSessionPanel onClose={() => {}} />);

    fireEvent.change(screen.getByTestId("field-model"), { target: { value: "override" } });
    fireEvent.click(screen.getByTestId("new-session-submit"));

    await waitFor(() => expect(spies.requestCreateSession).toHaveBeenCalledTimes(1));
    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(body.workspace).toBe("/w/a");
    expect(body.model).toBe("override");
    expect(body.sandbox).toBe("read-only");
    const persisted = useAppStore.getState().workspaceState.workspaces[0];
    expect(persisted?.defaults.model).toBeUndefined();
  });

  it("零工作区内联「先建工作区」，未填路径不可提交", () => {
    useAppStore.setState({
      workspaceState: { version: 1, workspaces: [], order: [] },
      selectedWorkspaceId: null,
      settings: settingsWith({ defaults: { preset: "standard", max_steps: 8 } }),
    });
    render(<NewSessionPanel onClose={() => {}} />);

    expect(screen.getByTestId("new-workspace-panel")).toBeInTheDocument();
    expect(screen.getByTestId("new-session-submit")).toBeDisabled();
    fireEvent.click(screen.getByTestId("new-session-submit"));
    expect(spies.requestCreateSession).not.toHaveBeenCalled();
  });

  it("工作区不可用时禁用提交并给出原因", () => {
    seedWorkspace();
    useAppStore.setState({ workspaceErrors: { w1: "宿主拒绝了这次创建请求" } });
    render(<NewSessionPanel onClose={() => {}} />);

    expect(screen.getByTestId("target-unavailable")).toHaveTextContent("宿主拒绝了这次创建请求");
    expect(screen.getByTestId("new-session-submit")).toBeDisabled();
  });
});
