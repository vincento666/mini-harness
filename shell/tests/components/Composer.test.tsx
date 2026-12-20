// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Composer from "../../src/components/Composer";
import type { EventRecord } from "../../src/core/events";
import { initialProjection } from "../../src/core/reduce";
import { useAppStore } from "../../src/stores/app";

function event(seq: number, type: string, payload: Record<string, unknown>): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s1",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

function ready(records: EventRecord[]): void {
  useAppStore.setState({
    phase: "ready",
    health: {
      protocol: 1,
      features: [],
      capabilities: {
        allow_danger_full_access: false,
        allow_auto_approval: false,
        max_sessions: 4,
        queue_depth: 1,
        approval_timeout_seconds: 5,
      },
    },
    sessions: [
      {
        session_id: "s1",
        title: "s1",
        status: "running",
        workspace: "/tmp",
        created_at: "2026-12-10T00:00:00Z",
        last_seq: records.length,
        turns: 1,
        parent_session_id: null,
        depth: 0,
      },
    ],
    currentSessionId: "s1",
    projection: { ...initialProjection, records, lastSeq: records.length },
    commands: [],
    commandsError: null,
    drafts: {},
    interactionError: null,
    cancelling: false,
    decidedApprovals: new Set<string>(),
    nowMs: Date.now(),
  });
}

describe("Composer takeover", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({
      currentSessionId: null,
      projection: initialProjection,
      sessions: [],
      interactionError: null,
      decidedApprovals: new Set<string>(),
      resuming: false,
      resumeError: null,
      modelSwitch: null,
      modelError: null,
      providers: [],
    });
  });

  it("审批请求原位接管并显示倒计时", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ commands: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    ready([
      event(0, "approval/request", {
        step_id: "st1",
        tool_call_id: "c1",
        name: "bash",
        arguments: { command: "pytest -q" },
      }),
    ]);

    render(<Composer />);
    expect(await screen.findByTestId("approval-bar")).toBeInTheDocument();
    expect(screen.getByTestId("approval-bar")).toHaveTextContent("bash");
    expect(screen.getByTestId("approval-bar")).toHaveTextContent("pytest -q");
    expect(screen.getByTestId("approval-timer")).toHaveTextContent(/剩余 [56]s/);
    expect(screen.getByTestId("composer-input")).toBeDisabled();
  });

  it("提交遇 404 优雅退场，不弹错误横幅", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/commands?")) {
          return Promise.resolve(
            new Response(JSON.stringify({ commands: [] }), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ error: { code: "NOT_FOUND", detail: "gone" } }), {
            status: 404,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }),
    );
    ready([
      event(0, "approval/request", {
        step_id: "st1",
        tool_call_id: "c1",
        name: "read",
        arguments: { path: "a.ts" },
      }),
    ]);

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("approval-approve"));
    await waitFor(() => expect(screen.queryByTestId("approval-bar")).not.toBeInTheDocument());
    expect(screen.queryByTestId("interaction-error")).not.toBeInTheDocument();
  });

  it("受理成功即收起审批条，不必等第二轮点击", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/commands?")) {
          return Promise.resolve(
            new Response(JSON.stringify({ commands: [] }), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ accepted: true }), {
            status: 202,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }),
    );
    ready([
      event(0, "approval/request", {
        step_id: "st1",
        tool_call_id: "c1",
        name: "bash",
        arguments: { command: "pytest -q" },
      }),
    ]);

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("approval-approve"));
    // 这里没有 approval/response 落盘：只靠受理结果收起，才不是「点两次」。
    await waitFor(() => expect(screen.queryByTestId("approval-bar")).not.toBeInTheDocument());
  });

  it("已结束会话不再有只读条与继续按钮；失败原因可重试", async () => {
    const resume = vi.fn().mockResolvedValue("busy");
    ready([]);
    useAppStore.setState({
      sessions: [
        {
          session_id: "s1",
          title: "s1",
          status: "ended",
          workspace: "/tmp",
          created_at: "2026-12-10T00:00:00Z",
          last_seq: 0,
          turns: 1,
          parent_session_id: null,
          depth: 0,
        },
      ],
      resumeSession: resume,
      resuming: false,
      resumeError: null,
    });

    render(<Composer />);
    expect(screen.queryByTestId("composer-ended")).toBeNull();
    expect(screen.queryByTestId("composer-resume")).toBeNull();
    expect(screen.queryByText("会话已结束（只读）")).toBeNull();
    expect(screen.getByTestId("composer-input")).toBeDisabled();
    expect(screen.getByTestId("composer-input")).toHaveAttribute("placeholder", "会话已结束");

    act(() => {
      useAppStore.setState({ resuming: true });
    });
    expect(screen.getByTestId("composer-input")).toHaveAttribute("placeholder", "正在恢复会话…");

    act(() => {
      useAppStore.setState({ resuming: false, resumeError: "会话仍在运行，无法恢复" });
    });
    expect(screen.getByTestId("resume-error")).toHaveTextContent("会话仍在运行，无法恢复");
    const retry = screen.getByTestId("resume-retry");
    expect(retry).toBeEnabled();
    fireEvent.click(retry);
    expect(resume).toHaveBeenCalledWith("s1");

    act(() => {
      useAppStore.setState({ resuming: true });
    });
    await waitFor(() => expect(screen.getByTestId("resume-retry")).toBeDisabled());
    expect(screen.getByTestId("resume-error")).toHaveTextContent("会话仍在运行，无法恢复");
  });

  it("子代理子会话只读查看：输入禁用并说明原因", () => {
    ready([]);
    useAppStore.setState({
      sessions: [
        {
          session_id: "s1",
          title: "子会话",
          status: "ended",
          workspace: "/tmp",
          created_at: "2026-12-10T00:00:00Z",
          last_seq: 0,
          turns: 1,
          parent_session_id: "parent",
          depth: 1,
        },
      ],
      resuming: false,
      resumeError: null,
    });

    render(<Composer />);
    expect(screen.getByTestId("composer-input")).toBeDisabled();
    expect(screen.getByTestId("composer-input")).toHaveAttribute(
      "placeholder",
      "子代理会话（只读查看）",
    );
    expect(screen.queryByTestId("composer-ended")).toBeNull();
    expect(screen.queryByTestId("composer-resume")).toBeNull();
  });

  it("模型控件显示当前选择，切换后标待生效并在下一轮落地", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/commands?")) {
        return Promise.resolve(
          new Response(JSON.stringify({ commands: [] }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/model")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              selection: {
                provider: "deepseek",
                model: "deepseek-chat",
                base_url: "https://api.deepseek.com",
                api_key_env: "DEEPSEEK_API_KEY",
                window: 32000,
                reserve: 2048,
              },
              applies: "next_turn",
              cursor: 1,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      throw new Error(`unexpected ${url} ${String(init?.method)}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    ready([
      event(0, "session/start", { provider: "mock" }),
      event(1, "model/request", {
        step_id: "t1",
        provider: "mock",
        model: null,
        window: 128000,
        reserve: 8192,
        fixture: "/tmp/a.json",
      }),
    ]);
    useAppStore.setState({
      settings: {
        ...useAppStore.getState().settings,
        profiles: [
          {
            name: "deepseek 档案",
            provider: "deepseek",
            model: "deepseek-chat",
            base_url: "https://api.deepseek.com",
            api_key_env: "DEEPSEEK_API_KEY",
            proxy: "",
            window: 32000,
            reserve: 2048,
          },
        ],
      },
    });

    render(<Composer />);
    expect(await screen.findByTestId("model-label")).toHaveTextContent("mock");

    fireEvent.click(screen.getByTestId("model-select"));
    const options = screen.getAllByTestId("model-option");
    // 只有设置里的档案是候选：内置 provider 不伪造进菜单（web-shell §6.1）。
    expect(options).toHaveLength(1);
    expect(options[0]).toHaveAttribute("data-key", "profile:deepseek 档案");
    fireEvent.click(options[0]);

    await waitFor(() =>
      expect(useAppStore.getState().modelSwitch?.selection.provider).toBe("deepseek"),
    );
    expect(await screen.findByTestId("model-pending")).toBeInTheDocument();
    expect(screen.getByTestId("model-label")).toHaveTextContent("deepseek/deepseek-chat");

    const posted = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/model"));
    expect(posted).toBeDefined();
    expect(JSON.parse(String(posted?.[1]?.body))).toEqual({
      provider: "deepseek",
      model: "deepseek-chat",
      base_url: "https://api.deepseek.com",
      api_key_env: "DEEPSEEK_API_KEY",
      window: 32000,
      reserve: 2048,
    });

    // 下一轮真的发了请求：待生效标记消失，选择以对象上的记录为准。
    useAppStore.setState((state) => ({
      projection: {
        ...state.projection,
        records: [
          ...state.projection.records,
          event(2, "model/request", {
            step_id: "t2",
            provider: "deepseek",
            model: "deepseek-chat",
            window: 32000,
            reserve: 2048,
          }),
        ],
      },
    }));
    await waitFor(() =>
      expect(screen.queryByTestId("model-pending")).not.toBeInTheDocument(),
    );
  });

  it("切换失败显示原因且不改当前选择", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/commands?")) {
          return Promise.resolve(
            new Response(JSON.stringify({ commands: [] }), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }),
          );
        }
        return Promise.resolve(
          new Response(
            JSON.stringify({
              error: {
                code: "MODEL_UNAVAILABLE",
                detail: "环境变量 DEEPSEEK_API_KEY 未设置或为空",
              },
            }),
            { status: 400, headers: { "Content-Type": "application/json" } },
          ),
        );
      }),
    );
    ready([
      event(0, "session/start", { provider: "mock" }),
      event(1, "model/request", { step_id: "t1", provider: "mock", window: 128000, reserve: 8192 }),
    ]);

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("model-select"));
    fireEvent.click(screen.getAllByTestId("model-option")[0]);

    expect(await screen.findByTestId("model-error")).toHaveTextContent(
      "MODEL_UNAVAILABLE: 环境变量 DEEPSEEK_API_KEY 未设置或为空",
    );
    expect(screen.getByTestId("model-label")).toHaveTextContent("mock");
    expect(screen.queryByTestId("model-pending")).not.toBeInTheDocument();
  });

  it("没有模型档案时给设置提示；已结束会话禁用控件", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ commands: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    ready([
      event(0, "session/start", { provider: "mock" }),
      event(1, "model/request", { step_id: "t1", provider: "mock", window: 128000, reserve: 8192 }),
    ]);
    useAppStore.setState({
      settings: { ...useAppStore.getState().settings, profiles: [] },
    });

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("model-select"));
    expect(screen.getByTestId("model-current")).toHaveTextContent("mock");
    expect(screen.getByTestId("model-menu")).toHaveTextContent("到设置里配置模型服务");
    expect(screen.queryAllByTestId("model-option")).toHaveLength(0);

    cleanup();
    useAppStore.setState((state) => ({
      sessions: state.sessions.map((session) => ({ ...session, status: "ended" as const })),
    }));
    render(<Composer />);
    const model = screen.getByTestId("model-select");
    expect(model).toBeDisabled();
    expect(model).toHaveAttribute("title", "会话已结束：无法切换模型（模型：mock）");
  });

  it("子代理子会话按 depth 只读：占位与模型/权限控件禁用", () => {
    ready([
      event(0, "session/start", {
        provider: "mock",
        model: "mock",
        sandbox: "workspace-write",
        approval: "ask",
      }),
      event(1, "turn/start", { turn_id: "t1", sandbox: "workspace-write", approval: "ask" }),
    ]);
    const session = useAppStore.getState().sessions[0]!;
    useAppStore.setState({
      sessions: [
        { ...session, status: "idle", depth: 1, parent_session_id: "p".repeat(32) },
      ],
    });
    render(<Composer />);
    const input = screen.getByTestId("composer-input");
    expect(input).toBeDisabled();
    expect(input).toHaveAttribute("placeholder", "子代理会话（只读查看）");
    expect(screen.queryByTestId("composer-send")).toBeNull();
    const model = screen.getByTestId("model-select");
    expect(model).toBeDisabled();
    expect(model).toHaveAttribute(
      "title",
      "子代理会话（只读查看）：无法切换模型（模型：mock/mock）",
    );
    const permission = screen.getByTestId("permission-select");
    expect(permission).toBeDisabled();
    expect(permission).toHaveAttribute(
      "title",
      "子代理会话（只读查看）：无法切换权限（权限：工作区可写）",
    );
  });

  it("问答选项提交后不重复显示", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/commands?")) {
          return Promise.resolve(
            new Response(JSON.stringify({ commands: [] }), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ accepted: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }),
    );
    ready([
      event(0, "question/asked", {
        question_id: "q1",
        question: "选哪个？",
        options: ["A", "B"],
      }),
    ]);

    render(<Composer />);
    expect(await screen.findByTestId("question-bar")).toHaveTextContent("选哪个？");
    fireEvent.click(screen.getByText("A"));
    await waitFor(() => expect(screen.queryByTestId("question-bar")).not.toBeInTheDocument());
  });
});

describe("新建会话后的焦点", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({ focusComposerNonce: 0 });
  });

  it("focusComposerNonce 变化后输入框重新获得焦点", () => {
    ready([]);
    render(<Composer />);

    const input = screen.getByTestId("composer-input");
    input.blur();
    expect(input).not.toHaveFocus();

    act(() => {
      useAppStore.setState({ focusComposerNonce: 1 });
    });

    expect(input).toHaveFocus();
  });
});

describe("Composer 输入卡与底行", () => {
  afterEach(cleanup);

  it("卡内上层输入、底行左权限右模型与圆形按钮，统计行在卡下", () => {
    ready([
      event(0, "session/start", { window: 1000, reserve: 100 }),
      event(1, "turn/start", { turn_id: "t1" }),
      event(2, "model/response", { step_id: "s1", usage: { input_tokens: 10, output_tokens: 5 } }),
    ]);
    const session = useAppStore.getState().sessions[0]!;
    useAppStore.setState({ sessions: [{ ...session, status: "idle" }] });
    render(<Composer />);

    const card = screen.getByTestId("composer-card");
    expect(card.className).toContain("composer-card");
    expect(card.className).toContain("rounded-panel");
    expect(card.className).toContain("bg-bubble");
    expect(card.className).toContain("gap-3");
    expect(card.className).not.toContain("overflow-hidden");

    const input = screen.getByTestId("composer-input");
    expect(input.className).toContain("min-h-9");
    expect(input.className).toContain("leading-6");
    expect(input.className).toContain("pl-[14px]");
    expect(input.className).not.toContain("border-line-strong");
    expect(input.className).not.toContain("bg-surface");

    const tools = card.querySelector(".composer-tools");
    expect(tools).not.toBeNull();
    expect(tools?.className).toContain("justify-between");
    expect(tools?.className).toContain("gap-3");

    const permission = screen.getByTestId("permission-select");
    const model = screen.getByTestId("model-select");
    const send = screen.getByTestId("composer-send");
    expect(tools?.contains(permission)).toBe(true);
    expect(tools?.contains(model)).toBe(true);
    expect(tools?.contains(send)).toBe(true);
    expect(permission.compareDocumentPosition(model) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(model.compareDocumentPosition(send) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(send.className).toContain("rounded-full");
    expect(send.className).toContain("h-8");
    expect(send.className).toContain("w-8");

    const usageBar = screen.getByTestId("usage-bar");
    expect(card.compareDocumentPosition(usageBar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByTestId("usage-turns")).toHaveTextContent("1 轮");
    expect(screen.getByTestId("usage-steps")).toHaveTextContent("1 步");
    expect(screen.getByTestId("usage-total")).toHaveTextContent("15 tok");
  });

  it("权限与模型 chip 始终带全名 title", () => {
    ready([
      event(0, "session/start", {
        provider: "mock",
        model: "mock",
        sandbox: "workspace-write",
        approval: "ask",
        window: 1000,
        reserve: 100,
      }),
      event(1, "turn/start", { turn_id: "t1", sandbox: "workspace-write", approval: "ask" }),
    ]);
    const session = useAppStore.getState().sessions[0]!;
    useAppStore.setState({ sessions: [{ ...session, status: "idle" }] });
    render(<Composer />);
    expect(screen.getByTestId("permission-select")).toHaveAttribute("title", "权限：工作区可写");
    expect(screen.getByTestId("model-select")).toHaveAttribute("title", "模型：mock/mock");
    expect(screen.getByTestId("permission-select")).toHaveAttribute(
      "aria-label",
      "权限：工作区可写",
    );
    expect(screen.getByTestId("model-select")).toHaveAttribute("aria-label", "模型：mock/mock");
  });

  it("接管态审批卡片在 composer 上方，输入卡保留但禁用", () => {
    ready([
      event(0, "session/start", { window: 1000, reserve: 100 }),
      event(1, "approval/request", {
        step_id: "st1",
        tool_call_id: "c1",
        name: "bash",
        arguments: { command: "ls" },
      }),
    ]);
    render(<Composer />);
    const bar = screen.getByTestId("approval-bar");
    const card = screen.getByTestId("composer-card");
    expect(screen.getByTestId("composer-input")).toBeDisabled();
    expect(bar.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const usageBar = screen.getByTestId("usage-bar");
    expect(bar.compareDocumentPosition(usageBar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("执行态与工作区/模型菜单（UAT-B2/B5/B13）", () => {
  afterEach(cleanup);

  it("上边框流光只在执行中挂 data-running", () => {
    ready([event(0, "session/start", {}), event(1, "turn/start", { turn_id: "t1" })]);
    render(<Composer />);
    expect(screen.getByTestId("composer-card")).toHaveAttribute("data-running", "true");

    cleanup();
    const session = useAppStore.getState().sessions[0]!;
    useAppStore.setState({ sessions: [{ ...session, status: "idle" }] });
    render(<Composer />);
    expect(screen.getByTestId("composer-card")).not.toHaveAttribute("data-running");
  });

  it("门户里选分组：下一条消息就建在该工作区", () => {
    ready([]);
    useAppStore.setState({
      currentSessionId: null,
      projection: { ...initialProjection, records: [], lastSeq: -1 },
      workspaceState: {
        version: 1,
        workspaces: [
          {
            id: "w1",
            path: "/tmp/demo",
            title: "演示",
            defaults: { preset: "standard" },
            createdAt: "2026-12-17T00:00:00Z",
          },
        ],
        order: ["w1"],
      },
      selectedWorkspaceId: null,
    });
    render(<Composer />);
    expect(screen.getByTestId("workspace-label")).toHaveTextContent("默认目录");

    fireEvent.click(screen.getByTestId("workspace-select"));
    fireEvent.click(screen.getByTestId("workspace-option"));
    expect(useAppStore.getState().workspaceState.lastSelectedWorkspaceId).toBe("w1");
  });

  it("门户里选模型：芯片立刻显示选择，重开菜单有勾选", () => {
    ready([]);
    useAppStore.setState({
      currentSessionId: null,
      projection: { ...initialProjection, records: [], lastSeq: -1 },
      providers: [
        {
          id: "p1",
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
      settings: { ...useAppStore.getState().settings, profiles: [] },
    });
    render(<Composer />);

    expect(screen.getByTestId("model-label")).toHaveTextContent("选择模型");
    fireEvent.click(screen.getByTestId("model-select"));
    fireEvent.click(screen.getByTestId("model-option"));

    expect(screen.getByTestId("model-label")).toHaveTextContent("deepseek/deepseek-chat");
    fireEvent.click(screen.getByTestId("model-select"));
    const option = screen.getByTestId("model-option");
    expect(option).toHaveAttribute("data-active", "true");
    expect(option).toHaveClass("selected");
  });

  it("门户里选权限：芯片立刻显示模式，重开菜单有勾选", () => {
    ready([]);
    useAppStore.setState({
      currentSessionId: null,
      projection: { ...initialProjection, records: [], lastSeq: -1 },
    });
    render(<Composer />);

    expect(screen.getByTestId("permission-label")).toHaveTextContent("—");
    fireEvent.click(screen.getByTestId("permission-select"));
    fireEvent.click(
      screen.getAllByTestId("permission-option").find((item) => item.dataset.mode === "readonly")!,
    );

    expect(screen.getByTestId("permission-label")).toHaveTextContent("只读");
    fireEvent.click(screen.getByTestId("permission-select"));
    const active = screen
      .getAllByTestId("permission-option")
      .filter((item) => item.getAttribute("data-active") === "true");
    expect(active).toHaveLength(1);
    expect(active[0]).toHaveAttribute("data-mode", "readonly");
    expect(active[0]).toHaveClass("selected");
  });

  it("设置里加过的宿主 provider 出现在模型菜单并可切换", () => {
    ready([event(0, "session/start", { provider: "mock" })]);
    const original = useAppStore.getState().switchModel;
    const switchModel = vi.fn().mockResolvedValue("ok");
    useAppStore.setState({
      switchModel,
      providers: [
        {
          id: "p1",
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
    });
    render(<Composer />);

    fireEvent.click(screen.getByTestId("model-select"));
    const option = screen.getByTestId("model-option");
    expect(option).toHaveAttribute("data-key", "provider:p1");
    expect(option).toHaveTextContent("deepseek/deepseek-chat");
    fireEvent.click(option);
    expect(switchModel).toHaveBeenCalledWith({
      provider: "deepseek",
      model: "deepseek-chat",
      base_url: "https://api.deepseek.com",
    });
    useAppStore.setState({ switchModel: original });
  });
});

describe("Composer 附件", () => {
  /** jsdom 的 File 没有 arrayBuffer；补上读法，其余仍是真 File（FormData 需要 Blob）。 */
  function textFile(name: string, content: string, type = "text/plain"): File {
    const bytes = new TextEncoder().encode(content);
    const file = new File([bytes], name, { type });
    Object.defineProperty(file, "arrayBuffer", {
      value: async () => bytes.buffer.slice(0, bytes.byteLength),
    });
    return file;
  }

  function json(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  }

  /** 会话 idle 才能发；附件端点与消息端点都记下来供断言。 */
  function idleWithProvider(vision: boolean): void {
    ready([event(0, "session/start", { provider: "mock" })]);
    useAppStore.setState((state) => ({
      sessions: state.sessions.map((entry) => ({ ...entry, status: "idle" as const, turns: 1 })),
      providers: [
        {
          id: "p1",
          mode: "custom",
          preset: "",
          provider: "mock",
          base_url: "",
          model: "mock",
          proxy: "",
          has_token: false,
          default: true,
          vision,
        },
      ],
    }));
  }

  function stubApi(upload: () => Response) {
    const messages: { url: string; body: string }[] = [];
    const uploads: { headers: Headers; body: BodyInit | null | undefined }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/commands?")) return json({ commands: [] });
        if (url.includes("/attachments")) {
          uploads.push({ headers: new Headers(init?.headers), body: init?.body });
          return upload();
        }
        if (url.includes("/messages")) {
          messages.push({ url, body: String(init?.body ?? "") });
          return json({ turn_id: "t1", cursor: 2, queued: false });
        }
        if (url.includes("/sessions")) return json({ sessions: [] });
        return json({});
      }),
    );
    return { messages, uploads };
  }

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({ providers: [] });
  });

  it("选中的文件成为 tag：文件名 + 类型 · 大小，可单独删除", async () => {
    idleWithProvider(true);
    stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    const input = screen.getByTestId("composer-file-input");
    fireEvent.change(input, {
      target: { files: [textFile("notes.txt", "hello\n")] },
    });

    const tag = await screen.findByTestId("composer-attachment");
    expect(tag).toHaveTextContent("notes.txt");
    expect(tag).toHaveTextContent("TXT · 6 B");

    fireEvent.click(screen.getByLabelText("移除附件 notes.txt"));
    expect(screen.queryByTestId("composer-attachment")).toBeNull();
  });

  it("发送时上传附件并把 id 带进消息请求体", async () => {
    idleWithProvider(true);
    const { messages } = stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: { files: [textFile("notes.txt", "hello\n")] },
    });
    await screen.findByTestId("composer-attachment");
    fireEvent.change(screen.getByTestId("composer-input"), { target: { value: "看下附件" } });
    fireEvent.click(screen.getByTestId("composer-send"));

    await waitFor(() => expect(messages).toHaveLength(1));
    expect(JSON.parse(messages[0]!.body)).toEqual({
      content: "看下附件",
      attachments: ["att-1"],
    });
    await waitFor(() => expect(screen.queryByTestId("composer-attachment")).toBeNull());
  });

  it("上传发裸字节 + X-Attachment-Name，中文展示名保留在 tag 上", async () => {
    idleWithProvider(true);
    const { uploads } = stubApi(() =>
      json({ id: "sha-1", name: "design.txt", mime: "text/plain", bytes: 6 }, 201),
    );
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: { files: [textFile("设计稿.txt", "hello\n")] },
    });
    const tag = await screen.findByTestId("composer-attachment");
    expect(tag).toHaveTextContent("设计稿.txt");

    fireEvent.change(screen.getByTestId("composer-input"), { target: { value: "发一下" } });
    fireEvent.click(screen.getByTestId("composer-send"));

    await waitFor(() => expect(uploads).toHaveLength(1));
    // 裸字节：body 就是文件本身，不是 multipart。
    expect(uploads[0]!.body).toBeInstanceOf(File);
    expect(uploads[0]!.body).not.toBeInstanceOf(FormData);
    const name = uploads[0]!.headers.get("X-Attachment-Name") ?? "";
    expect(name).toMatch(/^[\x20-\x7E]+$/);
    expect(name).toBe("attachment.txt");
    expect(name).not.toContain("设计稿");
  });

  it("最多 4 个附件：第 5 个被忽略并给提示", async () => {
    idleWithProvider(true);
    stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: {
        files: ["a.txt", "b.txt", "c.txt", "d.txt", "e.txt"].map((name) =>
          textFile(name, "x"),
        ),
      },
    });

    await waitFor(() => expect(screen.getAllByTestId("composer-attachment")).toHaveLength(4));
    expect(screen.getByTestId("composer-attachment-error")).toHaveTextContent("最多 4 个附件");
  });

  it("纯附件消息：content 为空也照发，不造空气泡", async () => {
    idleWithProvider(true);
    const { messages } = stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: { files: [textFile("notes.txt", "hello\n")] },
    });
    await screen.findByTestId("composer-attachment");
    expect(screen.getByTestId("composer-send")).toBeEnabled();
    fireEvent.click(screen.getByTestId("composer-send"));

    await waitFor(() => expect(messages).toHaveLength(1));
    expect(JSON.parse(messages[0]!.body)).toEqual({ content: "", attachments: ["att-1"] });
    expect(screen.queryByTestId("pending-message")).toBeNull();
    await waitFor(() => expect(screen.queryByTestId("composer-attachment")).toBeNull());
  });

  it("上传失败 fail-loud：报原因、不发送、附件留在框里", async () => {
    idleWithProvider(true);
    const { messages } = stubApi(() =>
      json({ error: { code: "ATTACHMENT_TOO_LARGE", detail: "超过上限" } }, 413),
    );
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: { files: [textFile("notes.txt", "hello\n")] },
    });
    await screen.findByTestId("composer-attachment");
    fireEvent.change(screen.getByTestId("composer-input"), { target: { value: "看下附件" } });
    fireEvent.click(screen.getByTestId("composer-send"));

    const notice = await screen.findByTestId("composer-attachment-error");
    expect(notice).toHaveTextContent("附件上传失败");
    expect(notice).toHaveTextContent("超过上限");
    expect(messages).toHaveLength(0);
    expect(screen.getByTestId("composer-attachment")).toHaveAttribute("data-state", "failed");
    expect(screen.getByTestId("composer-input")).toHaveValue("看下附件");
  });

  it("视觉未开启时图片被拦截，不进 tag 行", async () => {
    idleWithProvider(false);
    stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: { files: [new File(["png"], "shot.png", { type: "image/png" })] },
    });

    expect(await screen.findByTestId("composer-attachment-error")).toHaveTextContent(
      "未开启视觉",
    );
    expect(screen.queryByTestId("composer-attachment")).toBeNull();
  });

  it("PDF/DOCX 一律提示不支持", async () => {
    idleWithProvider(true);
    stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    fireEvent.change(screen.getByTestId("composer-file-input"), {
      target: { files: [new File(["%PDF"], "spec.pdf", { type: "application/pdf" })] },
    });

    expect(await screen.findByTestId("composer-attachment-error")).toHaveTextContent(
      "不支持 PDF / DOCX",
    );
  });

  it("拖拽文件入框同样走校验与 tag 行", async () => {
    idleWithProvider(true);
    stubApi(() => json({ id: "att-1" }));
    render(<Composer />);

    const card = screen.getByTestId("composer-card");
    const file = textFile("drag.md", "drag\n", "text/markdown");
    fireEvent.dragOver(card, { dataTransfer: { types: ["Files"] } });
    expect(screen.getByTestId("composer-drop-hint")).toBeInTheDocument();
    fireEvent.drop(card, { dataTransfer: { files: [file] } });

    await waitFor(() => expect(screen.getByTestId("composer-attachment")).toHaveTextContent("drag.md"));
    expect(screen.queryByTestId("composer-drop-hint")).toBeNull();
  });
});

describe("模型菜单的推理等级", () => {
  const json = (body: unknown): Response =>
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });

  const catalog = {
    providers: {
      deepseek: { levels: ["off", "low", "high", "max"], default: "high", source: "provider" },
      openrouter: { levels: ["low", "high"], default: "high", source: "provider" },
    },
    models: [{ provider: "openrouter", model: "deepseek/deepseek-chat", levels: [], default: null }],
  };

  /** 一条已生效的 provider 记录：菜单里的候选与「当前选择」指向同一行。 */
  function withProvider(provider: string, model: string, baseUrl: string): void {
    ready([
      event(0, "session/start", { provider }),
      event(1, "model/request", {
        step_id: "t1",
        provider,
        model,
        base_url: baseUrl,
        window: 128000,
        reserve: 8192,
        reasoning_effort: "high",
      }),
    ]);
    useAppStore.setState({
      providers: [
        {
          id: "p1",
          mode: "preset",
          preset: provider,
          provider,
          base_url: baseUrl,
          model,
          proxy: "",
          has_token: true,
          default: true,
        },
      ],
      sessions: useAppStore.getState().sessions.map((entry) => ({ ...entry, status: "idle" })),
    });
  }

  function stubMenuApi(): { posted: string[] } {
    const posted: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/commands?")) return Promise.resolve(json({ commands: [] }));
        if (url.endsWith("/models/efforts")) return Promise.resolve(json(catalog));
        if (url.endsWith("/model")) {
          posted.push(String(init?.body ?? ""));
          return Promise.resolve(
            json({
              selection: {
                provider: "deepseek",
                model: "deepseek-chat",
                base_url: "https://api.deepseek.com",
                api_key_env: "DEEPSEEK_API_KEY",
                window: 128000,
                reserve: 8192,
                reasoning_effort: "low",
              },
              degraded: null,
              applies: "next_turn",
              cursor: 2,
            }),
          );
        }
        if (url.endsWith("/providers")) {
          const record = {
            id: "p1",
            mode: "preset",
            preset: "deepseek",
            provider: "deepseek",
            base_url: "https://api.deepseek.com",
            model: "deepseek-chat",
            has_token: true,
            default: true,
            reasoning_effort: "low",
          };
          return Promise.resolve(json({ provider: record, default_provider_id: "p1" }));
        }
        return Promise.resolve(json({ providers: [], default_provider_id: null }));
      }),
    );
    return { posted };
  }

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({
      providers: [],
      effortCatalog: null,
      modelSwitch: null,
      modelError: null,
      modelNotice: null,
      settingsOpen: false,
    });
  });

  it("推理等级一行列出该模型的档位，选中后立刻提交强度", async () => {
    const api = stubMenuApi();
    withProvider("deepseek", "deepseek-chat", "https://api.deepseek.com");

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("model-select"));

    const effort = await screen.findByTestId("model-effort");
    expect(effort).toHaveTextContent("推理等级");
    // 目录里 deepseek 的默认档是 high：当前选择取的是记录上的生效值。
    expect(effort).toHaveAttribute("data-effort", "high");

    fireEvent.click(effort);
    const levels = screen.getAllByTestId("model-effort-option");
    expect(levels.map((item) => item.getAttribute("data-level"))).toEqual([
      "off",
      "low",
      "high",
      "max",
    ]);
    fireEvent.click(levels[1]!);

    await waitFor(() => expect(api.posted).toHaveLength(1));
    expect(JSON.parse(api.posted[0]!)).toEqual({ reasoning_effort: "low" });
    await waitFor(() =>
      expect(useAppStore.getState().modelSwitch?.selection.reasoning_effort).toBe("low"),
    );
  });

  it("菜单底部是进入模型设置的按钮，不再是一句说明文字", async () => {
    stubMenuApi();
    withProvider("deepseek", "deepseek-chat", "https://api.deepseek.com");

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("model-select"));

    const entry = await screen.findByTestId("model-settings");
    expect(entry).toHaveTextContent("进入模型设置");
    fireEvent.click(entry);

    expect(useAppStore.getState().settingsOpen).toBe(true);
    expect(screen.queryByTestId("model-menu")).toBeNull();
  });
});
