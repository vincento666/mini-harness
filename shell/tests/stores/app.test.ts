// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EventRecord, Frame } from "../../src/core/events";
import { initialProjection } from "../../src/core/reduce";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import type { SessionEntry } from "../../src/runtime/types";
import { useAppStore } from "../../src/stores/app";

function frame(seq: number, type: string, payload: Record<string, unknown> = {}): Frame {
  const record: EventRecord = {
    schema_version: 2,
    type,
    session_id: "s1",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
  return { kind: "durable", type, seq, record };
}

describe("store 取消与审批后的状态收口", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    useAppStore.setState({
      currentSessionId: null,
      projection: initialProjection,
      composerError: null,
      cancelling: false,
    });
  });

  it("turn/end 到达时清掉「上一条还在跑」并复位取消态", () => {
    useAppStore.setState({
      currentSessionId: "s1",
      composerError: "上一条还在跑",
      cancelling: true,
    });

    useAppStore.getState().applyFrame(frame(0, "turn/end", { stop_reason: "cancelled" }));

    expect(useAppStore.getState().composerError).toBeNull();
    expect(useAppStore.getState().cancelling).toBe(false);
  });

  it("审批受理后立刻记为已裁决，接管条与等待态一起退场", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ accepted: true }), {
          status: 202,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    useAppStore.setState({ currentSessionId: "s1" });

    const result = await useAppStore.getState().decideApproval("c1", "approve");

    expect(result).toBe("ok");
    expect(useAppStore.getState().decidedApprovals.has("c1")).toBe(true);
  });

  it("没有轮在跑时取消不留下「正在取消」", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ cancelled: false }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    useAppStore.setState({ currentSessionId: "s1", cancelling: true });

    const result = await useAppStore.getState().cancelTurn();

    expect(result).toBe("idle");
    expect(useAppStore.getState().cancelling).toBe(false);
  });
});

describe("provider 与新建会话的接线", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
    useAppStore.setState({
      settings: structuredClone(DEFAULT_SETTINGS),
      providers: [],
      providersLoaded: false,
      createError: null,
    });
  });

  it("壳里没有 default_provider_id 时吸收宿主默认记录", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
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
            default_provider_id: "p-1",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    useAppStore.setState({ settings: structuredClone(DEFAULT_SETTINGS) });

    await useAppStore.getState().loadProviders();

    expect(useAppStore.getState().settings.default_provider_id).toBe("p-1");
  });

  it("缺 provider 时创建失败换成可读引导，不抛后端技术错误", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: { code: "INVALID_ARGUMENT", detail: "--provider mock 需要 --fixture" },
          }),
          { status: 400, headers: { "Content-Type": "application/json" } },
        ),
      ),
    );
    useAppStore.setState({
      settings: structuredClone(DEFAULT_SETTINGS),
      createError: null,
      health: null,
    });

    const created = await useAppStore.getState().createSessionInWorkspace(null);

    expect(created).toBe(false);
    expect(useAppStore.getState().createError).toContain("还没有配置模型服务");
    expect(useAppStore.getState().createError).not.toContain("fixture");
  });
});

describe("会话标题由宿主模型总结", () => {
  function entry(overrides: Partial<SessionEntry> = {}): SessionEntry {
    return {
      session_id: "s1",
      title: "s1",
      status: "idle",
      workspace: "/tmp/ws",
      created_at: "2026-12-17T00:00:00Z",
      last_seq: 0,
      turns: 0,
      parent_session_id: null,
      depth: 0,
      ...overrides,
    };
  }

  function json(body: unknown): Response {
    return new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }

  afterEach(() => {
    vi.unstubAllGlobals();
    useAppStore.setState({
      currentSessionId: null,
      sessions: [],
      sessionsLoaded: false,
      pending: [],
      nextPendingId: 0,
      composerError: null,
    });
  });

  it("生成成功立刻把侧栏条目换成模型总结的标题", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        calls.push(url);
        if (url.endsWith("/sessions/s1/title")) {
          return json({ title: "修复登录崩溃", generated: true });
        }
        return json({ sessions: [entry({ title: "修复登录崩溃" })] });
      }),
    );
    useAppStore.setState({ sessions: [entry()] });

    await useAppStore.getState().generateSessionTitle("s1");

    expect(calls).toContain("/api/sessions/s1/title");
    expect(useAppStore.getState().sessions[0]?.title).toBe("修复登录崩溃");
  });

  it("标题失败静默：保留派生标题，不往主区写错误", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify({ error: { code: "INTERNAL", detail: "boom" } }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    useAppStore.setState({ sessions: [entry()] });

    await useAppStore.getState().generateSessionTitle("s1");

    expect(useAppStore.getState().sessions[0]?.title).toBe("s1");
    expect(useAppStore.getState().composerError).toBeNull();
  });

  it("历史会话（不是本页新建）发首条消息不请求标题", async () => {
    const titleCalls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/title")) {
          titleCalls.push(url);
          return json({ title: "修复登录崩溃", generated: true });
        }
        if (url.endsWith("/sessions/s1/messages")) {
          return json({ turn_id: "s1", cursor: 2, queued: false });
        }
        return json({ sessions: [entry({ title: "旧标题" })] });
      }),
    );
    useAppStore.setState({
      currentSessionId: "s1",
      sessions: [entry({ title: "旧标题" })],
      projection: initialProjection,
    });

    await useAppStore.getState().sendMessage("继续");
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(titleCalls).toHaveLength(0);
  });

  it.each([
    ["TEAM_QUEUE_FULL", "消息没有投递：成员收件箱已满 64 条", "收件箱队列已满"],
    ["SESSION_BUSY", "会话的待跑队列已满", "上一条还在跑"],
    ["SESSION_BUSY", "消息没有投递：成员收件箱已满 64 条", "收件箱队列已满"],
  ])("429 %s 显示对应提示：%s", async (code, detail, hint) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify({ error: { code, detail } }), {
          status: 429,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    useAppStore.setState({
      currentSessionId: "s1",
      sessions: [entry()],
      projection: initialProjection,
      composerError: null,
      pending: [],
    });

    const result = await useAppStore.getState().sendMessage("继续");

    expect(result).toBe("busy");
    expect(useAppStore.getState().composerError).toBe(hint);
    expect(useAppStore.getState().pending).toHaveLength(0);
  });

  it("受理新消息后自增锚点请求：App 据此把新气泡钉到视口上缘", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/sessions/s1/messages")) {
          return json({ turn_id: "s1", cursor: 2, queued: false });
        }
        return json({ sessions: [entry({ title: "旧标题" })] });
      }),
    );
    useAppStore.setState({
      currentSessionId: "s1",
      sessions: [entry({ title: "旧标题" })],
      projection: initialProjection,
      anchorRequest: 0,
    });

    await useAppStore.getState().sendMessage("继续");

    expect(useAppStore.getState().anchorRequest).toBe(1);
  });
});
