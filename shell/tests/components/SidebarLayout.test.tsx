// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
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
  it("标题行恰有三个图标按钮，新建会话是整行主按钮", () => {
    seed();
    render(<SessionSidebar />);

    const header = screen.getByTestId("sidebar-header");
    const buttons = within(header).getAllByRole("button");
    expect(buttons).toHaveLength(3);
    for (const testId of ["sessions-search-open", "new-workspace-open", "group-view-toggle"]) {
      const button = within(header).getByTestId(testId);
      expect(button.className).toContain("icon-btn");
      expect(button.getAttribute("aria-label")).toBeTruthy();
      expect(button.getAttribute("title")).toBeTruthy();
    }
    expect(within(header).getByTestId("group-view-toggle")).toHaveAttribute(
      "aria-label",
      "视图选项",
    );
    expect(within(header).getByTestId("group-view-toggle")).toHaveAttribute(
      "title",
      "视图选项（分组 / 排序 / 高级新建会话）",
    );
    const create = screen.getByTestId("new-session-open");
    expect(create.getAttribute("aria-label")).toBe("新会话");
    expect(create).toHaveTextContent("新会话");
    expect(create.className).toContain("new-session-btn");
    expect(create.nextElementSibling).toBe(screen.getByTestId("schedule-open"));
    expect(within(header).queryByTestId("new-session-custom")).toBeNull();
    expect(within(header).getByText("工作区")).toBeInTheDocument();
    expect(screen.queryByText("新建工作区")).toBeNull();
    expect(screen.queryByText("设置")).toBeNull();
  });

  it("桌面端侧栏顶栏可收起左栏", () => {
    seed();
    const onCollapse = vi.fn();
    render(<SessionSidebar onCollapse={onCollapse} />);
    fireEvent.click(screen.getByTestId("sidebar-collapse"));
    expect(onCollapse).toHaveBeenCalledTimes(1);
  });

  it("点遮罩关闭设置后焦点回 settings-open", () => {
    seed();
    render(<SessionSidebar />);
    fireEvent.click(screen.getByTestId("profile-menu"));
    const opener = screen.getByTestId("settings-open");
    opener.focus();
    fireEvent.click(opener);
    const dialog = screen.getByTestId("settings-dialog");
    const backdrop = dialog.parentElement;
    expect(backdrop).not.toBeNull();
    fireEvent.mouseDown(backdrop!);
    expect(screen.queryByTestId("settings-dialog")).toBeNull();
    expect(document.activeElement).toBe(opener);
  });

  it("设置进居中浮窗，Esc 关闭并保留 settings-panel 根", () => {
    seed();
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("profile-menu"));
    const opener = screen.getByTestId("settings-open");
    opener.focus();
    fireEvent.click(opener);
    const dialogs = screen.getAllByRole("dialog");
    expect(dialogs).toHaveLength(1);
    const dialog = screen.getByTestId("settings-dialog");
    expect(dialogs[0]).toBe(dialog);
    expect(dialog.getAttribute("aria-modal")).toBe("true");
    const panel = within(dialog).getByTestId("settings-panel");
    expect(panel.getAttribute("role")).toBeNull();
    expect(panel.getAttribute("aria-modal")).toBeNull();
    expect(screen.queryByTestId("settings-close")).toBeNull();
    expect(within(dialog).getAllByTestId("dialog-close")).toHaveLength(1);
    expect(document.activeElement).toBe(screen.getByTestId("dialog-close"));

    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(opener);
  });

  it("设置入口是带内圆的齿轮图标，内容面不带第二层外框", () => {
    seed();
    render(<SessionSidebar />);
    fireEvent.click(screen.getByTestId("profile-menu"));
    const svg = screen.getByTestId("settings-open").querySelector("svg");
    expect(svg?.getAttribute("width")).toBe("14");
    expect(svg?.getAttribute("height")).toBe("14");
    expect(svg?.getAttribute("viewBox")).toBe("0 0 16 16");
    expect(svg?.getAttribute("stroke")).toBe("currentColor");
    expect(svg?.getAttribute("stroke-width")).toBe("1.5");
    expect(svg?.querySelector("circle[cy='8'][cx='8']")).not.toBeNull();
    expect(svg?.innerHTML).not.toContain("M8 1.8v1.4");

    fireEvent.click(screen.getByTestId("settings-open"));
    const panel = screen.getByTestId("settings-panel");
    expect(panel.className).not.toContain("bg-surface");
    expect(panel.className).not.toContain("p-1");
    const dialog = screen.getByTestId("settings-dialog");
    expect(within(dialog).getAllByTestId("dialog-close")).toHaveLength(1);
  });

  it("新建分组进浮窗", () => {
    seed();
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("new-workspace-open"));
    expect(
      within(screen.getByRole("dialog")).getByTestId("new-workspace-panel"),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(screen.getByTestId("new-workspace-dialog")).toBe(screen.getByRole("dialog"));
    expect(screen.getByTestId("new-workspace-panel").className).toBe("space-y-2");
  });

  it("切换视图弹菜单，选平铺后分组头收起、选回来恢复", () => {
    seed();
    render(<SessionSidebar />);

    const toggle = screen.getByTestId("group-view-toggle");
    expect(toggle).toHaveAttribute("aria-haspopup", "menu");
    expect(screen.queryByTestId("view-menu")).toBeNull();

    fireEvent.click(toggle);
    expect(screen.getByTestId("view-menu")).toBeInTheDocument();
    expect(screen.getByTestId("view-mode-grouped")).toHaveAttribute("aria-checked", "true");

    fireEvent.click(screen.getByTestId("view-mode-flat"));
    expect(screen.queryByTestId("view-menu")).toBeNull();
    expect(document.querySelector(".session-groups")).toHaveClass("is-flat");
    expect(toggle).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(toggle);
    expect(screen.getByTestId("view-mode-flat")).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByTestId("view-mode-grouped"));
    expect(document.querySelector(".session-groups")).not.toHaveClass("is-flat");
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
