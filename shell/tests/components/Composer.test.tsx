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
    expect(screen.queryByTestId("composer-input")).not.toBeInTheDocument();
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

  it("只读会话提供继续此会话，恢复中禁用并显示失败原因", async () => {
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
    expect(screen.getByTestId("composer-ended")).toHaveTextContent("会话已结束（只读）");
    fireEvent.click(screen.getByTestId("composer-resume"));
    expect(resume).toHaveBeenCalledWith("s1");

    useAppStore.setState({ resuming: true, resumeError: "会话仍在运行，无法恢复" });
    await waitFor(() => expect(screen.getByTestId("composer-resume")).toBeDisabled());
    expect(screen.getByTestId("composer-resume")).toHaveTextContent("正在恢复…");
    expect(screen.getByTestId("resume-error")).toHaveTextContent("会话仍在运行，无法恢复");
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
