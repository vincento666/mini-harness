// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { groupSessions } from "../../src/core/workspaces";
import type { Workspace } from "../../src/core/workspaces";
import { saveWorkspaces } from "../../src/runtime/prefs";
import type { SessionEntry } from "../../src/runtime/types";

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

const KEY = "shell:workspaces:1";

function workspace(overrides: Partial<Workspace> = {}): Workspace {
  return {
    id: "w1",
    path: "/w/a",
    title: "A",
    defaults: { preset: "standard" },
    createdAt: "2026-12-13T00:00:00.000Z",
    ...overrides,
  };
}

function session(id: string, workspacePath: string): SessionEntry {
  return {
    session_id: id,
    title: id,
    status: "idle",
    workspace: workspacePath,
    created_at: "2026-12-13T00:00:00Z",
    last_seq: 0,
    turns: 0,
    parent_session_id: null,
    depth: 0,
  };
}

async function freshStore(): Promise<typeof import("../../src/stores/app").useAppStore> {
  vi.resetModules();
  const module = await import("../../src/stores/app");
  return module.useAppStore;
}

beforeEach(() => {
  localStorage.clear();
  spies.requestCreateSession.mockReset().mockResolvedValue({ session_id: "s1", cursor: 0 });
  spies.listSessions.mockReset().mockResolvedValue([]);
  spies.listCommands.mockReset().mockResolvedValue({ commands: [] });
  spies.loadSnapshot.mockReset().mockResolvedValue(null);
  spies.connectLiveSession.mockReset().mockResolvedValue(undefined);
});

describe("工作区状态切片", () => {
  it("启动时装载持久化的工作区与选中态", async () => {
    saveWorkspaces({
      version: 1,
      workspaces: [workspace(), workspace({ id: "w2", path: "/w/b" })],
      order: ["w2", "w1"],
      lastSelectedWorkspaceId: "w2",
    });

    const store = await freshStore();

    expect(store.getState().workspaceState.workspaces).toHaveLength(2);
    expect(store.getState().workspaceState.order).toEqual(["w2", "w1"]);
    expect(store.getState().selectedWorkspaceId).toBe("w2");
  });

  it("createWorkspace 生成 id 与 createdAt 并落盘，同路径复用", async () => {
    const uuid = vi.spyOn(crypto, "randomUUID").mockReturnValue("11111111-1111-1111-1111-111111111111");
    const store = await freshStore();

    const id = store.getState().createWorkspace({ path: "/w/a/", title: "A", defaults: { preset: "standard" } });
    expect(id).toBe("11111111-1111-1111-1111-111111111111");
    expect(store.getState().workspaceState.workspaces[0]?.path).toBe("/w/a");

    uuid.mockReturnValue("22222222-2222-2222-2222-222222222222");
    const again = store.getState().createWorkspace({ path: "/w/a", title: "改名" });
    expect(again).toBe("11111111-1111-1111-1111-111111111111");
    expect(store.getState().workspaceState.workspaces).toHaveLength(1);
    expect(store.getState().workspaceState.workspaces[0]?.title).toBe("改名");
    expect(JSON.parse(localStorage.getItem(KEY) ?? "{}").workspaces).toHaveLength(1);
    uuid.mockRestore();
  });

  it("updateWorkspace 不换 id、不发请求", async () => {
    saveWorkspaces({ version: 1, workspaces: [workspace()], order: ["w1"] });
    const store = await freshStore();
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);

    store.getState().updateWorkspace("w1", { title: "B", defaults: { preset: "readonly" } });

    const updated = store.getState().workspaceState.workspaces[0];
    expect(updated?.id).toBe("w1");
    expect(updated?.title).toBe("B");
    expect(updated?.defaults.preset).toBe("readonly");
    expect(fetchSpy).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("removeWorkspace 后会话回到「未分组」", async () => {
    saveWorkspaces({
      version: 1,
      workspaces: [workspace()],
      order: ["w1"],
      lastSelectedWorkspaceId: "w1",
    });
    const store = await freshStore();
    store.setState({ sessions: [session("s1", "/w/a")] });

    store.getState().removeWorkspace("w1");

    expect(store.getState().workspaceState.workspaces).toEqual([]);
    expect(store.getState().selectedWorkspaceId).toBeNull();
    const groups = groupSessions(store.getState().sessions, store.getState().workspaceState);
    expect(groups.map((group) => group.key)).toEqual(["ungrouped"]);
    expect(spies.requestCreateSession).not.toHaveBeenCalled();
  });

  it("selectWorkspace 写 lastSelectedWorkspaceId 并落盘；null 删键", async () => {
    saveWorkspaces({ version: 1, workspaces: [workspace()], order: ["w1"] });
    const store = await freshStore();

    store.getState().selectWorkspace("w1");
    expect(store.getState().selectedWorkspaceId).toBe("w1");
    expect(JSON.parse(localStorage.getItem(KEY) ?? "{}").lastSelectedWorkspaceId).toBe("w1");

    store.getState().selectWorkspace(null);
    expect(store.getState().selectedWorkspaceId).toBeNull();
    expect("lastSelectedWorkspaceId" in JSON.parse(localStorage.getItem(KEY) ?? "{}")).toBe(false);
  });

  it("重载后选中态回到 lastSelectedWorkspaceId", async () => {
    saveWorkspaces({
      version: 1,
      workspaces: [workspace()],
      order: ["w1"],
      lastSelectedWorkspaceId: "w1",
    });
    const first = await freshStore();
    first.getState().selectWorkspace("w1");

    const second = await freshStore();
    expect(second.getState().selectedWorkspaceId).toBe("w1");
    expect(second.getState().workspaceState.workspaces).toHaveLength(1);
  });
});

describe("createSessionInWorkspace", () => {
  beforeEach(() => {
    saveWorkspaces({
      version: 1,
      workspaces: [
        workspace({
          defaults: { preset: "readonly", model: "m2", max_steps: 3 },
        }),
      ],
      order: ["w1"],
    });
  });

  it("请求体深等于 planSessionBody(工作区, …)", async () => {
    const store = await freshStore();
    store.setState({ settings: { profiles: [], defaults: { preset: "standard", max_steps: 8 }, display: { theme: "system", showCodes: false }, notifications: { enabled: true } }, health: { protocol: 1 } });

    const ok = await store.getState().createSessionInWorkspace("w1");

    expect(ok).toBe(true);
    expect(spies.requestCreateSession).toHaveBeenCalledTimes(1);
    expect(spies.requestCreateSession).toHaveBeenCalledWith({
      sandbox: "read-only",
      approval: "ask",
      max_steps: 3,
      model: "m2",
      workspace: "/w/a",
    });
    expect(store.getState().currentSessionId).toBe("s1");
    expect(store.getState().workspaceErrors).toEqual({});
  });

  it("目标为 null 且无默认目录时请求体没有 workspace 键", async () => {
    const store = await freshStore();
    store.setState({ settings: { profiles: [], defaults: { preset: "standard" }, display: { theme: "system", showCodes: false }, notifications: { enabled: true } }, health: { protocol: 1 } });

    await store.getState().createSessionInWorkspace(null);

    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect("workspace" in body).toBe(false);
    expect(body).toEqual({ sandbox: "workspace-write", approval: "ask" });
  });

  it("目标为 null 时把 settings.defaults.workspace 带进请求体", async () => {
    const store = await freshStore();
    store.setState({
      settings: {
        profiles: [],
        defaults: { preset: "standard", workspace: "/w/default" },
        display: { theme: "system", showCodes: false },
        notifications: { enabled: true },
      },
      health: { protocol: 1 },
    });

    await store.getState().createSessionInWorkspace(null);

    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(body.workspace).toBe("/w/default");
  });

  it("门户显式选宿主 provider 与权限：覆盖工作区默认，端点键不进请求体", async () => {
    const store = await freshStore();
    store.setState({
      settings: {
        profiles: [],
        defaults: { preset: "standard", max_steps: 8 },
        display: { theme: "system", showCodes: false },
        notifications: { enabled: true },
      },
      health: { protocol: 1 },
    });

    await store.getState().createSessionInWorkspace("w1", undefined, {
      provider: { provider_id: "p1" },
      permission: { sandbox: "read-only", approval: "ask" },
    });

    expect(spies.requestCreateSession).toHaveBeenCalledWith({
      sandbox: "read-only",
      approval: "ask",
      max_steps: 3,
      provider_id: "p1",
      workspace: "/w/a",
    });
  });

  it("门户显式选档案：端点四项与强度进请求体，不带 provider_id", async () => {
    const store = await freshStore();
    store.setState({
      settings: {
        profiles: [],
        defaults: { preset: "standard", max_steps: 8 },
        display: { theme: "system", showCodes: false },
        notifications: { enabled: true },
      },
      health: { protocol: 1 },
    });

    await store.getState().createSessionInWorkspace("w1", undefined, {
      provider: {
        provider: "deepseek",
        model: "deepseek-chat",
        base_url: "https://api.deepseek.com",
        api_key_env: "DEEPSEEK_API_KEY",
        window: 32000,
        reserve: 2048,
        reasoning_effort: "high",
      },
      permission: { sandbox: "workspace-write", approval: "ask" },
    });

    expect(spies.requestCreateSession).toHaveBeenCalledWith({
      sandbox: "workspace-write",
      approval: "ask",
      max_steps: 3,
      provider: "deepseek",
      model: "deepseek-chat",
      base_url: "https://api.deepseek.com",
      api_key_env: "DEEPSEEK_API_KEY",
      window: 32000,
      reserve: 2048,
      reasoning_effort: "high",
      workspace: "/w/a",
    });
  });

  it("成功后 focusComposerNonce 递增", async () => {
    const store = await freshStore();
    const before = store.getState().focusComposerNonce;
    await store.getState().createSessionInWorkspace("w1");
    expect(store.getState().focusComposerNonce).toBe(before + 1);
  });

  it("INVALID_ARGUMENT 写 workspaceErrors 且只发一次", async () => {
    const store = await freshStore();
    // `vi.resetModules()` 后必须用同一模块实例的 `ApiError`，否则 `instanceof` 认不出。
    const { ApiError: RuntimeApiError } = await import("../../src/runtime/http");
    spies.requestCreateSession.mockRejectedValueOnce(
      new RuntimeApiError(400, "INVALID_ARGUMENT", "workspace 已被宿主固定"),
    );

    const ok = await store.getState().createSessionInWorkspace("w1");

    expect(ok).toBe(false);
    expect(spies.requestCreateSession).toHaveBeenCalledTimes(1);
    expect(store.getState().workspaceErrors.w1).toContain("workspace 已被宿主固定");
  });

  it("未分组失败写 createError（未分组组没有行内错误位）", async () => {
    const store = await freshStore();
    const { ApiError: RuntimeApiError } = await import("../../src/runtime/http");
    spies.requestCreateSession.mockRejectedValueOnce(
      new RuntimeApiError(400, "INVALID_ARGUMENT", "不行"),
    );

    await store.getState().createSessionInWorkspace(null);

    expect(store.getState().createError).toContain("不行");
    expect(store.getState().workspaceErrors.ungrouped).toBeUndefined();
  });
});
