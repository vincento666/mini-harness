// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import SessionCanvas from "../../src/components/SessionCanvas";
import SessionTopBar from "../../src/components/SessionTopBar";
import { useAppStore } from "../../src/stores/app";

function record(type: string, seq: number, payload: Record<string, unknown>): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-test",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

describe("SessionCanvas", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    useAppStore.setState({
      currentSessionId: null,
      sessions: [],
      projection: { lastSeq: -1, records: [], foldedTurns: 0 },
      nowMs: Date.now(),
      settings: structuredClone(DEFAULT_SETTINGS),
    });
  });

  it("已结束会话不显示只读回放徽标", () => {
    const records = [record("turn/start", 0, {})];
    useAppStore.setState({
      currentSessionId: "s-test",
      sessions: [
        {
          session_id: "s-test",
          title: "旧会话",
          status: "ended",
          workspace: "/w",
          created_at: "2026-12-10T00:00:00Z",
          last_seq: 0,
          turns: 1,
          parent_session_id: null,
          depth: 0,
        },
      ],
      projection: { lastSeq: 0, records, foldedTurns: 0 },
    });

    render(
      <>
        <SessionTopBar />
        <SessionCanvas />
      </>,
    );

    expect(screen.queryByTestId("readonly-badge")).toBeNull();
    expect(screen.queryByText("只读回放")).toBeNull();
    expect(screen.getByTestId("session-header-status")).toHaveAttribute("data-tone", "ended");
  });

  it("assistant 消息被打断时渲染「被打断」标记", () => {
    const records = [
      record("turn/start", 0, {}),
      record("model/request", 1, {}),
      record(
        "model/response",
        2,
        { blocks: [{ type: "text", text: "半截回复" }], step_id: "s1", interrupted: true },
      ),
    ];
    useAppStore.setState({
      currentSessionId: "s-test",
      projection: { lastSeq: 2, records, foldedTurns: 0 },
    });

    render(<SessionCanvas />);

    const row = screen.getByTestId("message-row");
    expect(row).toHaveTextContent("半截回复");
    expect(row).toHaveTextContent("被打断");
  });

  it("用户气泡下方是「时间 + 复制」动作行，不贴气泡右侧", () => {
    const records = [
      record("turn/start", 0, {}),
      record("user/message", 1, { source: { kind: "user" }, content: "问题" }),
    ];
    mount(records);

    const row = screen.getByTestId("message-row");
    expect(row).toHaveAttribute("data-role", "user");
    const actions = screen.getByTestId("message-actions");
    expect(row.lastElementChild).toBe(actions);
    const ids = Array.from(actions.children).map((child) => child.getAttribute("data-testid") ?? "");
    expect(ids.slice(0, 2)).toEqual(["message-time", "message-copy"]);
    expect(screen.getByTestId("message-time").textContent).toMatch(
      /^\d{1,2} 月 \d{1,2} 日 \d{2}:\d{2}$/,
    );
    // 助手正文下面的动作行不带时间（只跟用户气泡走）。
    expect(screen.queryAllByTestId("message-time")).toHaveLength(1);
  });

  it("助手消息动作行最右显示本回合 token 消耗，用户消息那排不显示", () => {
    mount([
      record("turn/start", 0, { turn_id: "t1" }),
      record("user/message", 1, { source: { kind: "user" }, content: "问" }),
      record("step/start", 2, { step_id: "s1" }),
      record("model/request", 3, { step_id: "s1" }),
      record("model/response", 4, {
        step_id: "s1",
        blocks: [{ type: "text", text: "答" }],
        usage: { input_tokens: 100, cache_read_tokens: 40, output_tokens: 20 },
      }),
      record("step/end", 5, { step_id: "s1", stop_reason: "model_stop" }),
      record("turn/end", 6, { steps: 1, tool_calls: 0 }),
    ]);

    const tokens = screen.getByTestId("message-tokens");
    // 四桶合计：输入 100（未缓存）+ 缓存读 40 + 输出 20。
    expect(tokens.textContent).toBe("160 tokens");
    expect(tokens.getAttribute("title")).toContain("含缓存 40");
    expect(tokens.getAttribute("title")).toContain("输出 20");

    const actions = screen.getAllByTestId("message-actions");
    expect(actions[0]?.querySelector('[data-testid="message-tokens"]')).toBeNull();
    expect(actions[1]?.lastElementChild).toBe(tokens);
  });

  function round(): EventRecord[] {
    return [
      record("turn/start", 0, { turn_id: "t1" }),
      record("user/message", 1, { content: "跑一下", source: { kind: "user" } }),
      record("model/request", 2, { step_id: "s1" }),
      record("assistant/chunk", 3, {
        type: "reasoning-delta",
        step_id: "s1",
        block_index: 0,
        text: "想",
      }),
      record("tool/call", 4, {
        step_id: "s1",
        tool_call_id: "c1",
        name: "bash",
        arguments: { command: "ls" },
      }),
      record("error/fence", 5, {
        step_id: "s1",
        tool_call_id: "c1",
        code: "WRITE_WITHOUT_READ",
        detail: "先读再写",
      }),
      record("tool/result", 6, {
        step_id: "s1",
        tool_call_id: "c1",
        outcome: "OK",
        content: "a.ts",
      }),
      record("model/response", 7, { step_id: "s1", blocks: [{ type: "text", text: "好了" }] }),
      record("turn/end", 8, { turn_id: "t1", steps: 1, tool_calls: 1 }),
    ];
  }

  function mount(records: EventRecord[]): void {
    useAppStore.setState({
      currentSessionId: "s-test",
      projection: { lastSeq: records[records.length - 1]?.seq ?? -1, records, foldedTurns: 0 },
    });
    render(<SessionCanvas />);
  }

  /** 交互总标题默认收起：要看轮标题先展开它。 */
  function expandInteractions(): void {
    for (const title of screen.queryAllByTestId("interaction-title")) {
      if (title.getAttribute("aria-expanded") === "false") fireEvent.click(title);
    }
  }

  it("交互收口后等 grace 再自动收起，期间保持展开", () => {
    vi.useFakeTimers();
    const records = [
      record("turn/start", 0, {}),
      record("user/message", 1, { source: { kind: "user" }, content: "问题" }),
      record("step/start", 2, {}),
    ];
    mount(records);
    const title = () => screen.getByTestId("interaction-title");
    expect(title()).toHaveAttribute("aria-expanded", "true");

    // turn/end 落地：不在同一帧收起，留 500ms 给目标续轮。
    act(() => {
      useAppStore.setState({
        projection: {
          lastSeq: 3,
          foldedTurns: 0,
          records: [
            ...records,
            record("turn/end", 3, { steps: 1, tool_calls: 0, stop_reason: "MODEL_COMPLETED" }),
          ],
        },
      });
    });
    expect(title()).toHaveAttribute("aria-expanded", "true");

    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(title()).toHaveAttribute("aria-expanded", "false");
    vi.useRealTimers();
  });

  it("运行中手动开合过总标题，收口后仍按默认收起（UAT-B4）", () => {
    vi.useFakeTimers();
    const records = [
      record("turn/start", 0, {}),
      record("user/message", 1, { source: { kind: "user" }, content: "问题" }),
      record("step/start", 2, {}),
    ];
    mount(records);
    const title = () => screen.getByTestId("interaction-title");
    expect(title()).toHaveAttribute("aria-expanded", "true");

    // 运行中开合只是「看一眼过程」，不该把收口后的自动折叠钉死。
    fireEvent.click(title());
    expect(title()).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(title());
    expect(title()).toHaveAttribute("aria-expanded", "true");

    act(() => {
      useAppStore.setState({
        projection: {
          lastSeq: 3,
          foldedTurns: 0,
          records: [
            ...records,
            record("turn/end", 3, { steps: 1, tool_calls: 0, stop_reason: "MODEL_COMPLETED" }),
          ],
        },
      });
    });
    act(() => {
      vi.advanceTimersByTime(500);
    });
    expect(title()).toHaveAttribute("aria-expanded", "false");
    vi.useRealTimers();
  });

  it("轮首父行默认折叠，消息与回答仍在原处", () => {
    const records = round();
    mount(records);
    expandInteractions();

    const rows = screen.getAllByTestId(
      /^(turn-group|message-row|tool-row|reasoning-row|fence-card)$/,
    );
    // 用户消息与助手正文同级，轮次头只承载思考与工具步骤，因此排在用户消息之后。
    expect(rows[0]).toHaveAttribute("data-testid", "message-row");
    expect(rows[1]).toHaveAttribute("data-testid", "turn-group");
    expect(rows[1]).toHaveAttribute("data-running", "false");
    expect(screen.getByTestId("turn-group-title")).toHaveTextContent("已执行命令");
    expect(screen.getAllByTestId("message-row")).toHaveLength(2);
    expect(screen.queryByTestId("tool-row")).toBeNull();
    expect(screen.queryByTestId("reasoning-row")).toBeNull();
    // 折叠起来的围栏不是「游离围栏」，不能跑到画布末尾去。
    expect(screen.queryByTestId("fence-card")).toBeNull();
  });

  it("运行中不再出现「执行中」行：总标题写动作，折叠步骤只留正在跑的一行", () => {
    mount([
      record("turn/start", 0, {}),
      record("user/message", 1, { source: { kind: "user" }, content: "问题" }),
      record("step/start", 2, { step_id: "s1" }),
      record("tool/call", 3, {
        step_id: "s1",
        tool_call_id: "c1",
        name: "bash",
        arguments: { command: "ls" },
      }),
      record("tool/result", 4, { step_id: "s1", tool_call_id: "c1", outcome: "OK", content: "a" }),
      record("step/end", 5, { step_id: "s1", stop_reason: "TOOL_CALLS" }),
      record("step/start", 6, { step_id: "s2" }),
      record("tool/call", 7, {
        step_id: "s2",
        tool_call_id: "c2",
        name: "read",
        arguments: { path: "a.ts" },
      }),
    ]);

    // 轮标题行并入总标题：动作写在总标题上，秒数也在同一行右侧。
    expect(screen.queryByTestId("turn-group")).toBeNull();
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("正在读取文件");
    expect(screen.getByTestId("interaction-elapsed")).toHaveTextContent(/^\d+s$/);
    // 折叠的步骤只留正在跑的那一行动作。
    expect(screen.getByTestId("turn-preview")).toBeInTheDocument();
    expect(screen.getAllByTestId("tool-row")).toHaveLength(1);
  });

  it("展开父行后过程行回来，工具卡自身折叠独立", () => {
    const records = round();
    mount(records);
    expandInteractions();
    const toggle = () => {
      const button = screen.getByTestId("turn-group").querySelector("button[aria-expanded]");
      expect(button).not.toBeNull();
      fireEvent.click(button as HTMLButtonElement);
    };

    toggle();

    expect(screen.getByTestId("turn-group")).toHaveAttribute("data-open", "true");
    expect(screen.getByTestId("tool-row")).toHaveTextContent("bash");
    expect(screen.getByTestId("reasoning-row")).toHaveTextContent("想");
    expect(screen.getByTestId("fence-card")).toBeInTheDocument();
    // 展开父行不代开工具卡自己的详情：那一层仍是独立折叠块。
    expect(screen.getByTestId("tool-row").querySelector("pre")).toBeNull();
    // 默认不显示原始状态码。
    expect(screen.queryByTestId("fence-code")).toBeNull();

    // 收起父行不吞消息。
    toggle();
    expect(screen.queryByTestId("tool-row")).toBeNull();
    expect(screen.getAllByTestId("message-row")).toHaveLength(2);
  });

  it("画布内只有父行承载相位：没有 composer-status", () => {
    const records = [
      record("turn/start", 0, {}),
      record("model/request", 1, { step_id: "s1" }),
      record("assistant/chunk", 2, {
        type: "reasoning-delta",
        step_id: "s1",
        block_index: 0,
        text: "想",
      }),
    ];
    useAppStore.setState({
      currentSessionId: "s-test",
      projection: { lastSeq: 2, records, foldedTurns: 0 },
    });

    render(<SessionCanvas />);

    expect(screen.queryByTestId("composer-status")).toBeNull();
    // 会话级任务头与独立状态行已退役：改名保留也会在这里红。
    expect(screen.queryByTestId("task-summary")).toBeNull();
    expect(screen.queryByTestId("status-row")).toBeNull();
    // 运行中不再另起「执行中」一行：总标题直接写当前动作。
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("正在思考");
    expect(screen.queryByTestId("turn-group")).toBeNull();
  });

  it("三轮各一个父行，不复用会话级任务头", () => {
    const records: EventRecord[] = [];
    let seq = 0;
    for (const turn of [1, 2, 3]) {
      records.push(record("turn/start", seq++, { turn_id: `t${turn}` }));
      records.push(record("user/message", seq++, { content: `第${turn}轮`, source: { kind: "user" } }));
      records.push(
        record("model/response", seq++, { step_id: `s${turn}`, blocks: [{ type: "text", text: "好" }] }),
      );
      records.push(record("turn/end", seq++, { turn_id: `t${turn}`, steps: 1, tool_calls: 0 }));
    }
    mount(records);
    expandInteractions();

    const groups = screen.getAllByTestId("turn-group");
    expect(groups).toHaveLength(3);
    // 父行恒在轮尾：最后一轮之后不再有会话级汇总行。
    expect(screen.queryByTestId("task-summary")).toBeNull();
  });

  it("awaiting 超 10s 的等待提示是中性色，被打断尝试仍是琥珀", () => {
    vi.spyOn(Date, "now").mockReturnValue(1_000);
    const records = [
      record("turn/start", 0, {}),
      record("model/request", 1, { step_id: "s1" }),
      record("model/attempt", 2, {
        step_id: "s1",
        status: "error",
        partial_blocks: [{ type: "text", text: "半截" }],
      }),
    ];
    useAppStore.setState({
      currentSessionId: "s-test",
      nowMs: 20_000,
      projection: { lastSeq: 2, records, foldedTurns: 0 },
    });

    render(<SessionCanvas />);

    const hint = screen.getByTestId("status-hint");
    expect(hint.className).toContain("text-fg-muted");
    expect(hint.className).not.toContain("text-amber");
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("正在等待模型响应");

    // 标题行并入总标题后没有可点的轮标题：没有预览行时内容直接摊开。
    expect(screen.getByTestId("attempt-row").className).toContain("text-amber-300");
  });

  it("原始状态码只在调试开关打开时出现", () => {
    useAppStore.setState({
      settings: {
        ...structuredClone(DEFAULT_SETTINGS),
        display: { ...DEFAULT_SETTINGS.display, showCodes: true },
      },
    });
    const records = round();
    mount(records);
    expandInteractions();
    fireEvent.click(
      screen.getByTestId("turn-group").querySelector("button[aria-expanded]") as HTMLButtonElement,
    );

    // 调试码用中性对调配色，两主题都保持高对比（语义 token `fg` 两主题都等于 n-100）。
    expect(screen.getByTestId("fence-code")).toHaveTextContent("WRITE_WITHOUT_READ");
    expect(screen.getByTestId("fence-code")).toHaveClass("text-fg");
    // 教学元素保留卡片：本轮只给过程行与单行状态去边框。
    expect(screen.getByTestId("fence-card").className).toContain("border");
  });

  it("正文与单行状态不再套卡片", () => {
    useAppStore.setState({
      settings: {
        ...structuredClone(DEFAULT_SETTINGS),
      },
      currentSessionId: "s-test",
      projection: {
        lastSeq: 4,
        foldedTurns: 0,
        records: [
          record("turn/start", 0, { turn_id: "t1" }),
          record("user/message", 1, { content: "跑一下", source: { kind: "user" } }),
          record("model/retry", 2, { step_id: "s1", attempt: 1 }),
          record("model/response", 3, { step_id: "s1", blocks: [{ type: "text", text: "好了" }] }),
          record("model/attempt", 4, {
            step_id: "s2",
            status: "error",
            partial_blocks: [{ type: "text", text: "半截" }],
          }),
        ],
      },
      commandResults: [{ id: 1, name: "status", ok: true, output: "clean" }],
    });

    render(<SessionCanvas />);

    const messages = screen.getAllByTestId("message-row");
    const assistant = messages.find((row) => row.getAttribute("data-role") === "assistant");
    const user = messages.find((row) => row.getAttribute("data-role") === "user");
    expect(assistant).toBeDefined();
    expect(user).toBeDefined();
    // 助手正文直接排在画布上：无底、无边框、无圆角。
    expect(assistant?.className).not.toMatch(/\bbg-/);
    expect(assistant?.className).not.toMatch(/\bborder\b|\brounded\b/);
    // 用户消息仍用单一底色块区分说话人（气泡在行内，圆角 20、内边距 8/12）。
    expect(user?.className).toContain("msg-row user");
    const bubble = user?.querySelector(".bubble");
    expect(bubble).not.toBeNull();
    expect(bubble?.className).toContain("bubble");
    expect(bubble?.className).not.toContain("rounded-md");

    // 运行中标题行并入总标题：没有预览行时内容直接摊开。
    for (const testId of ["retry-row", "attempt-row", "command-result"]) {
      const node = screen.getByTestId(testId);
      expect(node.className, testId).not.toMatch(/\bborder\b|\brounded\b/);
    }
    // 被打断尝试保留琥珀文字，但不再有底色。
    expect(screen.getByTestId("attempt-row").className).toContain("text-amber-300");
    // 「跳到事件」是 ghost 图标按钮：静置无边框，hover 才出底色。
    for (const source of screen.getAllByTestId("message-source")) {
      expect(source.className).not.toMatch(/\bborder\b/);
      expect(source.className).toContain("hover:bg-surface-hover");
      expect(source.className).toContain("h-6");
      expect(source.textContent).toBe("");
      expect(source.getAttribute("aria-label")).toBe("跳到事件");
    }
    // 「复制正文」同样是纯图标按钮。
    for (const copy of screen.getAllByTestId("message-copy")) {
      expect(copy.textContent).toBe("");
      expect(copy.getAttribute("aria-label")).toBe("复制正文");
      expect(copy.getAttribute("title")).toBe("复制正文");
    }
  });

  it("snapshot 基线与 durable 回放走同一 Markdown 结构", () => {
    const text = "## 标题\n\n- 一\n\n```ts\nconst a = 1;\n```";
    useAppStore.setState({
      currentSessionId: "s-test",
      projection: { lastSeq: 0, records: [record("turn/start", 0, {})], foldedTurns: 0 },
      baseline: {
        lastSeq: 10,
        rows: [{ kind: "message", role: "assistant", text, seq: null, interrupted: false }],
      },
    });
    const snapshotRender = render(<SessionCanvas />);
    const snapshotTags = Array.from(
      snapshotRender.container.querySelector('[data-testid="baseline-message"]')?.children[0]
        ?.querySelectorAll("h2, ul, li, pre") ?? [],
    ).map((node) => node.tagName);
    snapshotRender.unmount();

    useAppStore.setState({
      baseline: null,
      projection: {
        lastSeq: 2,
        records: [
          record("turn/start", 0, {}),
          record("model/response", 1, {
            blocks: [{ type: "text", text }],
            step_id: "s1",
          }),
        ],
        foldedTurns: 0,
      },
    });
    render(<SessionCanvas />);
    const durableTags = Array.from(
      screen
        .getByTestId("message-row")
        .querySelectorAll('[data-testid="markdown-body"] h2, [data-testid="markdown-body"] ul, [data-testid="markdown-body"] li, [data-testid="markdown-body"] pre'),
    ).map((node) => node.tagName);

    expect(snapshotTags.length).toBeGreaterThan(0);
    expect(durableTags).toEqual(snapshotTags);
  });
});
