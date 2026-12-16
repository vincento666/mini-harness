// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EventRecord, Frame } from "../../src/core/events";
import { initialProjection } from "../../src/core/reduce";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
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
