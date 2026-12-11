// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../src/runtime/http";
import type { SessionEntry } from "../../src/runtime/types";

const spies = vi.hoisted(() => ({
  loadSnapshot: vi.fn(),
  connectLiveSession: vi.fn(),
  replayHistory: vi.fn(),
  requestResume: vi.fn(),
}));

vi.mock("../../src/runtime/controller", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../src/runtime/controller")>();
  return { ...actual, ...spies };
});

const { useAppStore } = await import("../../src/stores/app");

const ID = "a".repeat(32);

function entry(status: SessionEntry["status"]): SessionEntry {
  return {
    session_id: ID,
    title: "旧会话",
    status,
    workspace: "/w",
    created_at: "2026-12-10T00:00:00Z",
    last_seq: 3,
    turns: 1,
    parent_session_id: null,
    depth: 0,
  };
}

beforeEach(() => {
  spies.requestResume.mockReset();
  spies.loadSnapshot.mockReset().mockResolvedValue(null);
  spies.connectLiveSession.mockReset().mockResolvedValue(undefined);
  useAppStore.setState({
    currentSessionId: ID,
    sessions: [entry("ended")],
    resuming: false,
    resumeError: null,
  });
});

afterEach(() => {
  useAppStore.setState({ currentSessionId: null, sessions: [], resuming: false, resumeError: null });
});

describe("resumeSession", () => {
  it("成功后替换条目为 idle 并以活流路径重开连接", async () => {
    spies.requestResume.mockResolvedValue(entry("idle"));

    const result = await useAppStore.getState().resumeSession(ID);

    expect(result).toBe("ok");
    expect(useAppStore.getState().sessions[0].status).toBe("idle");
    expect(spies.loadSnapshot).toHaveBeenCalledWith(ID, expect.anything());
    expect(spies.connectLiveSession).toHaveBeenCalledWith(ID, expect.anything());
    expect(spies.replayHistory).not.toHaveBeenCalled();
    expect(useAppStore.getState().resumeError).toBeNull();
  });

  it("SESSION_BUSY 与 WORKSPACE_MISSING 不混淆", async () => {
    spies.requestResume.mockRejectedValueOnce(new ApiError(409, "SESSION_BUSY", "还在跑"));
    expect(await useAppStore.getState().resumeSession(ID)).toBe("busy");
    expect(useAppStore.getState().resumeError).toBe("会话仍在运行，无法恢复");

    spies.requestResume.mockRejectedValueOnce(
      new ApiError(409, "WORKSPACE_MISSING", "工作区不存在"),
    );
    expect(await useAppStore.getState().resumeSession(ID)).toBe("error");
    expect(useAppStore.getState().resumeError).toBe("WORKSPACE_MISSING: 工作区不存在");
  });

  it("SESSION_NOT_FOUND 给出明确文案", async () => {
    spies.requestResume.mockRejectedValueOnce(new ApiError(404, "SESSION_NOT_FOUND", "没有"));
    expect(await useAppStore.getState().resumeSession(ID)).toBe("not-found");
    expect(useAppStore.getState().resumeError).toBe("宿主里找不到这个会话");
  });

  it("恢复中重入不发第二个请求、不改状态", async () => {
    let resolve: (value: SessionEntry) => void = () => {};
    spies.requestResume.mockReturnValue(new Promise<SessionEntry>((done) => (resolve = done)));

    const first = useAppStore.getState().resumeSession(ID);
    expect(await useAppStore.getState().resumeSession(ID)).toBe("no-session");
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
    expect(useAppStore.getState().sessions[0].status).toBe("ended");

    resolve(entry("idle"));
    expect(await first).toBe("ok");
  });

  it("等待期间切走会话：不把旧会话的流接回当前画布", async () => {
    let resolve: (value: SessionEntry) => void = () => {};
    spies.requestResume.mockReturnValue(new Promise<SessionEntry>((done) => (resolve = done)));

    const pending = useAppStore.getState().resumeSession(ID);
    useAppStore.getState().selectSession("b".repeat(32));
    resolve(entry("idle"));

    expect(await pending).toBe("no-session");
    expect(spies.connectLiveSession).not.toHaveBeenCalledWith(ID, expect.anything());
  });

  it("切换会话清掉恢复错误", () => {
    useAppStore.setState({ resumeError: "会话仍在运行，无法恢复", resuming: true });
    useAppStore.getState().selectSession(null);
    expect(useAppStore.getState().resumeError).toBeNull();
    expect(useAppStore.getState().resuming).toBe(false);
  });
});
