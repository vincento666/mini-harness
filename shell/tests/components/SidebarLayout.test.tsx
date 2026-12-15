// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import SessionSidebar from "../../src/components/SessionSidebar";
import type { Workspace } from "../../src/core/workspaces";
import { useAppStore } from "../../src/stores/app";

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

function seed(): void {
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
    sessions: [],
    sessionsLoaded: true,
    sessionsError: null,
    currentSessionId: null,
    projection: { lastSeq: -1, records: [], foldedTurns: 0 },
    decidedApprovals: new Set<string>(),
    workspaceState: { version: 1, workspaces: [workspace()], order: ["w1"] },
    workspacesLoaded: true,
    selectedWorkspaceId: null,
    workspaceErrors: {},
    createError: null,
  });
}

afterEach(() => {
  cleanup();
  seed();
});

describe("侧栏标题行与浮窗", () => {
  it("标题行恰有四个图标按钮，底部不再有文字入口", () => {
    seed();
    render(<SessionSidebar />);

    const header = screen.getByTestId("sidebar-header");
    const buttons = within(header).getAllByRole("button");
    expect(buttons).toHaveLength(4);
    for (const testId of [
      "new-session-open",
      "new-session-custom",
      "new-workspace-open",
      "settings-open",
    ]) {
      const button = within(header).getByTestId(testId);
      expect(button.getAttribute("aria-label")).toBeTruthy();
      expect(button.getAttribute("title")).toBeTruthy();
    }
    expect(screen.queryByText("新建工作区")).toBeNull();
    expect(screen.queryByText("设置")).toBeNull();
  });

  it("设置进居中浮窗，Esc 关闭并保留 settings-panel 根", () => {
    seed();
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("settings-open"));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByTestId("settings-panel")).toBeInTheDocument();
    expect(dialog.getAttribute("aria-modal")).toBe("true");

    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("自定义新建与新建分组都进浮窗", () => {
    seed();
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("new-session-custom"));
    expect(
      within(screen.getByRole("dialog")).getByTestId("new-session-panel"),
    ).toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();

    fireEvent.click(screen.getByTestId("new-workspace-open"));
    expect(
      within(screen.getByRole("dialog")).getByTestId("new-workspace-panel"),
    ).toBeInTheDocument();
  });
});

describe("分组菜单浮层与文案", () => {
  it("分组菜单是固定定位浮层，Esc 与侧栏滚动都关闭", () => {
    seed();
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("workspace-menu-w1"));
    const panel = screen.getByTestId("workspace-menu-panel-w1");
    expect(panel).toHaveAttribute("role", "menu");
    expect(panel.style.position).toBe("fixed");

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("workspace-menu-panel-w1")).toBeNull();

    fireEvent.click(screen.getByTestId("workspace-menu-w1"));
    expect(screen.getByTestId("workspace-menu-panel-w1")).toBeInTheDocument();
    fireEvent.scroll(screen.getByTestId("session-sidebar"));
    expect(screen.queryByTestId("workspace-menu-panel-w1")).toBeNull();
  });

  it("界面文案叫「分组」，可访问名也同步", () => {
    seed();
    render(<SessionSidebar />);

    expect(screen.getByTestId("workspace-menu-w1").getAttribute("aria-label")).toContain("分组");
    fireEvent.click(screen.getByTestId("workspace-menu-w1"));
    expect(screen.getByTestId("workspace-set-default-w1")).toHaveTextContent("设为默认分组");
  });
});
