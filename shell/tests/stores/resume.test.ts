// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../src/runtime/http";
import type { SessionEntry } from "../../src/runtime/types";

const spies = vi.hoisted(() => ({
  loadSnapshot: vi.fn(),
  connectLiveSession: vi.fn(),
  replayHistory: vi.fn(),
  requestResume: vi.fn(),
  requestSendMessage: vi.fn(),
  listSessions: vi.fn(),
}));

vi.mock("../../src/runtime/controller", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../src/runtime/controller")>();
  return { ...actual, ...spies };
});

const { useAppStore } = await import("../../src/stores/app");

const ID = "a".repeat(32);

function entry(
  status: SessionEntry["status"],
  patch: Partial<SessionEntry> = {},
): SessionEntry {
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
    ...patch,
  };
}

beforeEach(() => {
  spies.requestResume.mockReset();
  spies.requestSendMessage.mockReset();
  spies.listSessions.mockReset().mockResolvedValue([]);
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

  it("恢复中重入不发第二个请求、共享同一结果", async () => {
    let resolve: (value: SessionEntry) => void = () => {};
    spies.requestResume.mockReturnValue(new Promise<SessionEntry>((done) => (resolve = done)));

    const first = useAppStore.getState().resumeSession(ID);
    const second = useAppStore.getState().resumeSession(ID);
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
    expect(useAppStore.getState().resuming).toBe(true);
    expect(useAppStore.getState().sessions[0].status).toBe("ended");

    resolve(entry("idle"));
    expect(await first).toBe("ok");
    expect(await second).toBe("ok");
    expect(spies.loadSnapshot).toHaveBeenCalledTimes(1);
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

const OTHER = "b".repeat(32);

describe("打开已结束会话", () => {
  beforeEach(() => {
    spies.replayHistory.mockReset().mockResolvedValue(undefined);
    useAppStore.setState({
      currentSessionId: null,
      sessions: [entry("ended")],
      resuming: false,
      resumeError: null,
    });
  });

  it("顶层会话自动恢复并只走活流路径", async () => {
    spies.requestResume.mockResolvedValue(entry("idle"));

    useAppStore.getState().selectSession(ID);
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
    expect(spies.requestResume).toHaveBeenCalledWith(ID);

    await vi.waitFor(() => expect(useAppStore.getState().sessions[0].status).toBe("idle"));
    await vi.waitFor(() =>
      expect(spies.connectLiveSession).toHaveBeenCalledWith(ID, expect.anything()),
    );
    expect(spies.loadSnapshot).toHaveBeenCalledWith(ID, expect.anything());
    expect(spies.replayHistory).not.toHaveBeenCalled();
    expect(useAppStore.getState().resuming).toBe(false);
    expect(useAppStore.getState().resumeError).toBeNull();
  });

  it("子代理子会话（depth > 0）只读查看、不自动 resume", async () => {
    useAppStore.setState({
      sessions: [entry("ended", { depth: 1, parent_session_id: "p".repeat(32) })],
    });

    useAppStore.getState().selectSession(ID);
    expect(spies.requestResume).not.toHaveBeenCalled();
    await vi.waitFor(() => expect(spies.replayHistory).toHaveBeenCalledTimes(1));
    expect(spies.replayHistory.mock.calls[0][0]).toBe(ID);
    expect(spies.connectLiveSession).not.toHaveBeenCalled();
    expect(useAppStore.getState().sessions[0].status).toBe("ended");
  });

  it("子代理子会话即使条目为 idle 也只读查看；resumeSession 不为其发请求", async () => {
    useAppStore.setState({
      sessions: [entry("idle", { depth: 1, parent_session_id: "p".repeat(32) })],
    });

    useAppStore.getState().selectSession(ID);
    expect(spies.requestResume).not.toHaveBeenCalled();
    await vi.waitFor(() => expect(spies.replayHistory).toHaveBeenCalledTimes(1));
    expect(spies.loadSnapshot).not.toHaveBeenCalled();
    expect(spies.connectLiveSession).not.toHaveBeenCalled();
    expect(await useAppStore.getState().resumeSession(ID)).toBe("no-session");
    expect(spies.requestResume).not.toHaveBeenCalled();
  });

  it("自动恢复失败：写分类文案、回退历史但不置回放终态", async () => {
    spies.requestResume.mockRejectedValue(new ApiError(409, "WORKSPACE_MISSING", "工作区不存在"));
    spies.replayHistory.mockImplementation(
      async (_id: string, options: { onConnection: (state: unknown) => void }) => {
        options.onConnection({
          status: "ended",
          failures: 0,
          endReason: "history_complete",
          endCode: null,
        });
      },
    );

    useAppStore.getState().selectSession(ID);
    await vi.waitFor(() =>
      expect(useAppStore.getState().resumeError).toBe("WORKSPACE_MISSING: 工作区不存在"),
    );
    await vi.waitFor(() => expect(spies.replayHistory).toHaveBeenCalledTimes(1));
    expect(useAppStore.getState().connection.status).not.toBe("ended");
    expect(useAppStore.getState().sessions[0].status).toBe("ended");
    expect(useAppStore.getState().resuming).toBe(false);
  });

  it("SESSION_NOT_FOUND 回退历史也失败时保留错误、不崩溃", async () => {
    spies.requestResume.mockRejectedValue(new ApiError(404, "SESSION_NOT_FOUND", "没有"));
    spies.replayHistory.mockRejectedValue(new ApiError(404, "SESSION_NOT_FOUND", "没有"));

    useAppStore.getState().selectSession(ID);
    await vi.waitFor(() =>
      expect(useAppStore.getState().resumeError).toBe("宿主里找不到这个会话"),
    );
    await vi.waitFor(() => expect(spies.replayHistory).toHaveBeenCalledTimes(1));
    await Promise.resolve();
    expect(useAppStore.getState().resumeError).toBe("宿主里找不到这个会话");
    expect(useAppStore.getState().sessions[0].status).toBe("ended");
    expect(useAppStore.getState().resuming).toBe(false);
  });

  it("失败后重试成功：清空错误、条目转 idle 并走活流", async () => {
    spies.requestResume
      .mockRejectedValueOnce(new ApiError(409, "WORKSPACE_MISSING", "工作区不存在"))
      .mockResolvedValueOnce(entry("idle"));

    useAppStore.getState().selectSession(ID);
    await vi.waitFor(() =>
      expect(useAppStore.getState().resumeError).toBe("WORKSPACE_MISSING: 工作区不存在"),
    );
    await vi.waitFor(() => expect(spies.replayHistory).toHaveBeenCalledTimes(1));

    expect(await useAppStore.getState().resumeSession(ID)).toBe("ok");
    expect(spies.requestResume).toHaveBeenCalledTimes(2);
    expect(useAppStore.getState().sessions[0].status).toBe("idle");
    expect(useAppStore.getState().resumeError).toBeNull();
    expect(useAppStore.getState().resuming).toBe(false);
    await vi.waitFor(() =>
      expect(spies.connectLiveSession).toHaveBeenCalledWith(ID, expect.anything()),
    );
  });

  it("等待期间切走：晚到成功仍更新条目，但不接流、不改新会话状态", async () => {
    useAppStore.setState({ sessions: [entry("ended"), entry("idle", { session_id: OTHER })] });
    let resolve: (value: SessionEntry) => void = () => {};
    spies.requestResume.mockReturnValue(new Promise<SessionEntry>((done) => (resolve = done)));

    useAppStore.getState().selectSession(ID);
    useAppStore.getState().selectSession(OTHER);
    spies.connectLiveSession.mockClear();
    useAppStore.setState({ resuming: true });
    resolve(entry("idle"));

    await vi.waitFor(() =>
      expect(
        useAppStore.getState().sessions.find((item) => item.session_id === ID)?.status,
      ).toBe("idle"),
    );
    expect(spies.connectLiveSession).not.toHaveBeenCalledWith(ID, expect.anything());
    expect(useAppStore.getState().resuming).toBe(true);
    expect(useAppStore.getState().resumeError).toBeNull();
  });

  it("等待期间切走：晚到失败不把错误写到新会话", async () => {
    useAppStore.setState({ sessions: [entry("ended"), entry("idle", { session_id: OTHER })] });
    let reject: (error: unknown) => void = () => {};
    spies.requestResume.mockReturnValue(
      new Promise<SessionEntry>((_done, fail) => (reject = fail)),
    );

    useAppStore.getState().selectSession(ID);
    useAppStore.getState().selectSession(OTHER);
    useAppStore.setState({ resuming: true });
    reject(new ApiError(404, "SESSION_NOT_FOUND", "没有"));

    await Promise.resolve();
    await Promise.resolve();
    expect(useAppStore.getState().resumeError).toBeNull();
    expect(useAppStore.getState().resuming).toBe(true);
    expect(spies.replayHistory).not.toHaveBeenCalled();
  });

  it("恢复在途切走再切回同一会话：仍只发一个 POST，并复用同一结果", async () => {
    useAppStore.setState({ sessions: [entry("ended"), entry("idle", { session_id: OTHER })] });
    let resolve: (value: SessionEntry) => void = () => {};
    spies.requestResume.mockReturnValue(new Promise<SessionEntry>((done) => (resolve = done)));

    useAppStore.getState().selectSession(ID);
    useAppStore.getState().selectSession(OTHER);
    useAppStore.getState().selectSession(ID);
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
    expect(useAppStore.getState().resuming).toBe(true);

    resolve(entry("idle"));
    await vi.waitFor(() =>
      expect(
        useAppStore.getState().sessions.find((item) => item.session_id === ID)?.status,
      ).toBe("idle"),
    );
    await vi.waitFor(() =>
      expect(spies.connectLiveSession).toHaveBeenCalledWith(ID, expect.anything()),
    );
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
    expect(spies.replayHistory).not.toHaveBeenCalled();
  });
});

describe("已结束会话发送续接", () => {
  beforeEach(() => {
    spies.requestSendMessage
      .mockReset()
      .mockResolvedValue({ turn_id: "t1", cursor: 4, queued: false });
    spies.requestResume.mockReset();
    spies.replayHistory.mockReset().mockResolvedValue(undefined);
    useAppStore.setState({
      currentSessionId: ID,
      sessions: [entry("ended")],
      resuming: false,
      resumeError: null,
      composerError: null,
    });
  });

  it("发送前先续接，成功后再落消息", async () => {
    spies.requestResume.mockResolvedValue(entry("idle"));

    expect(await useAppStore.getState().sendMessage("继续")).toBe("sent");
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
    expect(spies.requestSendMessage).toHaveBeenCalledTimes(1);
    expect(spies.requestSendMessage).toHaveBeenCalledWith(ID, "继续", []);
    expect(useAppStore.getState().resumeError).toBeNull();
  });

  it("续接失败不发消息，原因留在恢复横幅", async () => {
    spies.requestResume.mockRejectedValue(
      new ApiError(400, "INVALID_ARGUMENT", "缺少密钥"),
    );

    expect(await useAppStore.getState().sendMessage("继续")).toBe("error");
    expect(spies.requestSendMessage).not.toHaveBeenCalled();
    expect(useAppStore.getState().resumeError).toBe("INVALID_ARGUMENT: 缺少密钥");
  });

  it("条目状态过期（宿主回 SESSION_NOT_FOUND）时续接后重试一次", async () => {
    useAppStore.setState({ sessions: [entry("idle")] });
    spies.requestResume.mockResolvedValue(entry("idle"));
    spies.requestSendMessage
      .mockRejectedValueOnce(new ApiError(404, "SESSION_NOT_FOUND", "没有会话"))
      .mockResolvedValueOnce({ turn_id: "t1", cursor: 9, queued: false });

    expect(await useAppStore.getState().sendMessage("继续")).toBe("sent");
    expect(spies.requestSendMessage).toHaveBeenCalledTimes(2);
    expect(spies.requestResume).toHaveBeenCalledTimes(1);
  });
});
