// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { DEFAULT_SETTINGS } from "../../src/runtime/prefs";
import SessionCanvas from "../../src/components/SessionCanvas";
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
    useAppStore.setState({
      currentSessionId: null,
      sessions: [],
      projection: { lastSeq: -1, records: [], foldedTurns: 0 },
      taskExpanded: false,
      settings: structuredClone(DEFAULT_SETTINGS),
    });
  });

  it("只读回放会话显示徽标", () => {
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

    render(<SessionCanvas />);

    expect(screen.getByTestId("readonly-badge")).toHaveTextContent("只读回放");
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
      taskExpanded: false,
    });
    render(<SessionCanvas />);
  }

  it("任务头在最前，收起时只留消息与回答", () => {
    const records = round();
    mount(records);

    const rows = screen.getAllByTestId(/task-summary|message-row|tool-row|reasoning-row|fence-card/);
    expect(rows[0]).toHaveAttribute("data-testid", "task-summary");
    expect(rows[0]).toHaveTextContent("已完成");
    expect(screen.getAllByTestId("message-row")).toHaveLength(2);
    expect(screen.queryByTestId("tool-row")).toBeNull();
    expect(screen.queryByTestId("reasoning-row")).toBeNull();
    // 被收起的过程行不是「游离围栏」，不能跑到画布末尾去。
    expect(screen.queryByTestId("fence-card")).toBeNull();
  });

  it("展开任务头后过程行回来，工具卡自身折叠独立", () => {
    const records = round();
    mount(records);
    const toggle = () => {
      const button = screen.getByTestId("task-summary").querySelector("button[aria-expanded]");
      expect(button).not.toBeNull();
      fireEvent.click(button as HTMLButtonElement);
    };

    toggle();

    expect(useAppStore.getState().taskExpanded).toBe(true);
    expect(screen.getByTestId("tool-row")).toHaveTextContent("bash");
    expect(screen.getByTestId("reasoning-row")).toHaveTextContent("想");
    expect(screen.getByTestId("fence-card")).toBeInTheDocument();
    // 展开任务头不代开工具卡自己的详情：那一层仍是独立折叠块。
    expect(screen.getByTestId("tool-row").querySelector("pre")).toBeNull();
    // 默认不显示原始状态码。
    expect(screen.queryByTestId("fence-code")).toBeNull();

    // 工具卡自己的展开/收起不随任务头变化。
    toggle();
    expect(screen.queryByTestId("tool-row")).toBeNull();
  });

  it("关闭自动折叠时任务头只是统计条，过程行始终可见", () => {
    useAppStore.setState({
      settings: {
        ...structuredClone(DEFAULT_SETTINGS),
        display: { ...DEFAULT_SETTINGS.display, autoCollapse: false },
      },
    });
    const records = round();
    mount(records);

    expect(
      screen.getByTestId("task-summary").querySelector("button[aria-expanded]"),
    ).toBeNull();
    expect(screen.getByTestId("tool-row")).toBeInTheDocument();
  });

  it("原始状态码只在调试开关打开时出现", () => {
    useAppStore.setState({
      settings: {
        ...structuredClone(DEFAULT_SETTINGS),
        display: { ...DEFAULT_SETTINGS.display, autoCollapse: false, showCodes: true },
      },
    });
    const records = round();
    mount(records);

    // 调试码用中性对调配色，两主题都保持高对比。
    expect(screen.getByTestId("fence-code")).toHaveTextContent("WRITE_WITHOUT_READ");
    expect(screen.getByTestId("fence-code")).toHaveClass("text-neutral-100");
    // 教学元素保留卡片：本轮只给过程行与单行状态去边框。
    expect(screen.getByTestId("fence-card").className).toContain("border");
  });

  it("正文与单行状态不再套卡片", () => {
    useAppStore.setState({
      settings: {
        ...structuredClone(DEFAULT_SETTINGS),
        display: { ...DEFAULT_SETTINGS.display, autoCollapse: false },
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
    // 用户消息仍用单一底色块区分说话人。
    expect(user?.className).toContain("bg-surface-raised");
    expect(user?.className).toContain("rounded-md");

    for (const testId of ["retry-row", "attempt-row", "command-result"]) {
      const node = screen.getByTestId(testId);
      expect(node.className, testId).not.toMatch(/\bborder\b|\brounded\b/);
    }
    // 被打断尝试保留琥珀文字，但不再有底色。
    expect(screen.getByTestId("attempt-row").className).toContain("text-amber-300");
    // 「来源」是 ghost 动作按钮：静置无边框，hover 才出底色。
    for (const source of screen.getAllByTestId("message-source")) {
      expect(source.className).not.toMatch(/\bborder\b/);
      expect(source.className).toContain("hover:bg-surface-hover");
      expect(source.className).toContain("min-h-6");
    }
  });
});
