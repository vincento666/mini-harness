// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import SessionHeader from "../../src/components/SessionHeader";
import type { EventRecord } from "../../src/core/events";

function record(type: string, seq: number, payload: Record<string, unknown> = {}): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "0123456789abcdef",
    seq,
    ts: "2026-12-13T00:00:00Z",
    payload,
  };
}

const session = {
  session_id: "0123456789abcdef",
  title: "多轮任务",
  status: "running",
  workspace: "/tmp/fallback",
};

function start(extra: Record<string, unknown> = {}): EventRecord {
  return record("session/start", 0, {
    provider: "mock",
    model: "mock",
    sandbox: "workspace-write",
    approval: "ask",
    workspace: "/tmp/ws",
    ...extra,
  });
}

afterEach(cleanup);

describe("SessionHeader", () => {
  it("显示会话事实并把原文放进 title", () => {
    render(<SessionHeader session={session} records={[start()]} />);
    expect(screen.getByTestId("canvas-current")).toHaveTextContent("多轮任务");
    expect(screen.getByTestId("session-header-id")).toHaveTextContent("01234567");
    expect(screen.getByTestId("session-header-id")).toHaveAttribute(
      "title",
      "0123456789abcdef",
    );
    expect(screen.getByTestId("session-header-workspace")).toHaveTextContent("/tmp/ws");
    expect(screen.getByTestId("session-header-workspace")).toHaveAttribute("title", "/tmp/ws");
    expect(screen.getByTestId("session-header-model")).toHaveTextContent("mock/mock");
    expect(screen.getByTestId("session-header-approval")).toHaveTextContent("询问");
    expect(screen.getByTestId("session-header-approval")).toHaveAttribute("title", "approval=ask");
    expect(screen.getByTestId("session-header-sandbox")).toHaveTextContent("工作区可写");
    expect(screen.getByTestId("session-header-sandbox")).toHaveAttribute(
      "title",
      "sandbox=workspace-write",
    );
    expect(screen.getByTestId("session-header-status")).toHaveAttribute("data-tone", "running");
    expect(screen.queryByTestId("session-header-danger")).toBeNull();
  });

  it("缺 session/start 时字段显示 —，工作区回退到条目", () => {
    render(<SessionHeader session={session} records={[record("user/message", 1)]} />);
    expect(screen.getByTestId("canvas-current")).toHaveTextContent("多轮任务");
    expect(screen.getByTestId("session-header-workspace")).toHaveTextContent("/tmp/fallback");
    expect(screen.getByTestId("session-header-model")).toHaveTextContent("—");
    expect(screen.getByTestId("session-header-approval")).toHaveTextContent("—");
    expect(screen.getByTestId("session-header-sandbox")).toHaveTextContent("—");
  });

  it("工作区两处都缺时显示宿主默认目录", () => {
    render(
      <SessionHeader session={{ ...session, workspace: "" }} records={[record("user/message", 1)]} />,
    );
    expect(screen.getByTestId("session-header-workspace")).toHaveTextContent("宿主默认目录");
  });

  it("完全访问另出红色徽标", () => {
    render(<SessionHeader session={session} records={[start({ sandbox: "danger-full-access" })]} />);
    expect(screen.getByTestId("session-header-danger")).toHaveTextContent("完全访问");
    expect(screen.getByTestId("session-header-sandbox")).toHaveTextContent("完全访问");
  });

  it("已结束会话不显示只读徽标，状态仍为已结束", () => {
    render(<SessionHeader session={{ ...session, status: "ended" }} records={[start()]} />);
    expect(screen.queryByTestId("readonly-badge")).toBeNull();
    expect(screen.queryByText("只读回放")).toBeNull();
    expect(screen.getByTestId("session-header-status")).toHaveAttribute("data-tone", "ended");
    expect(screen.getByTestId("session-header-status")).toHaveTextContent("已结束");
  });

  it("标题为空时回退到 id 前 8 位", () => {
    render(<SessionHeader session={{ ...session, title: "" }} records={[start()]} />);
    expect(screen.getByTestId("canvas-current")).toHaveTextContent("01234567");
  });

  it("未闭合审批显示琥珀等待审批", () => {
    const records = [
      start(),
      record("approval/request", 1, { tool_call_id: "c1", name: "write", args: {} }),
    ];
    render(<SessionHeader session={session} records={records} />);
    expect(screen.getByTestId("session-header-status")).toHaveAttribute("data-tone", "pending");
    expect(screen.getByTestId("session-header-status")).toHaveTextContent("等待审批");
  });
});
