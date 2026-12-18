// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import NewWorkspacePanel from "../../src/components/NewWorkspacePanel";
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

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  useAppStore.setState({
    workspaceState: { version: 1, workspaces: [], order: [] },
    selectedWorkspaceId: null,
  });
});

describe("NewWorkspacePanel", () => {
  it("已知工作区下拉按路径去重，选中即填入路径", () => {
    useAppStore.setState({
      workspaceState: {
        version: 1,
        workspaces: [
          workspace(),
          workspace({ id: "w1b", path: "/w/a/", title: "重复" }),
          workspace({ id: "w2", path: "/w/b", title: "B" }),
        ],
        order: ["w1", "w1b", "w2"],
      },
    });
    render(<NewWorkspacePanel />);

    const options = Array.from(
      (screen.getByTestId("new-workspace-known") as HTMLSelectElement).options,
    ).map((option) => option.value);
    expect(options).toEqual(["", "/w/a", "/w/b"]);

    fireEvent.change(screen.getByTestId("new-workspace-known"), { target: { value: "/w/b" } });
    expect(screen.getByTestId("new-workspace-path")).toHaveValue("/w/b");
    expect(screen.getByTestId("new-workspace-duplicate")).toHaveTextContent("已存在");
  });

  it("相对路径被拒绝且不建工作区", () => {
    render(<NewWorkspacePanel />);

    fireEvent.change(screen.getByTestId("new-workspace-path"), { target: { value: "./work" } });
    fireEvent.click(screen.getByTestId("new-workspace-submit"));

    expect(screen.getByTestId("new-workspace-error")).toHaveTextContent("必须是绝对路径");
    expect(useAppStore.getState().workspaceState.workspaces).toEqual([]);
  });

  it("绝对路径建成工作区并回报 id", () => {
    const created = vi.fn();
    render(<NewWorkspacePanel onCreated={created} />);

    fireEvent.change(screen.getByTestId("new-workspace-path"), { target: { value: "/w/new/" } });
    fireEvent.change(screen.getByTestId("new-workspace-title"), { target: { value: "新工作区" } });
    fireEvent.click(screen.getByTestId("new-workspace-submit"));

    const state = useAppStore.getState().workspaceState;
    expect(state.workspaces).toHaveLength(1);
    expect(state.workspaces[0]?.path).toBe("/w/new");
    expect(state.workspaces[0]?.title).toBe("新工作区");
    expect(created).toHaveBeenCalledWith(state.workspaces[0]?.id);
  });

  it("重复路径提示复用而不是新增", () => {
    useAppStore.setState({
      workspaceState: { version: 1, workspaces: [workspace()], order: ["w1"] },
    });
    render(<NewWorkspacePanel />);

    fireEvent.change(screen.getByTestId("new-workspace-path"), { target: { value: "/w/a" } });
    expect(screen.getByTestId("new-workspace-duplicate")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("new-workspace-submit"));
    expect(useAppStore.getState().workspaceState.workspaces).toHaveLength(1);
  });

  it("桌面壳里给原生目录选择器，选中即回填；浏览器里没有这个按钮", async () => {
    const pickDirectory = vi.fn(() => Promise.resolve("/picked/dir"));
    (window as unknown as { minihnsDesktop?: unknown }).minihnsDesktop = { pickDirectory };
    try {
      render(<NewWorkspacePanel />);
      fireEvent.click(screen.getByTestId("new-workspace-pick"));
      expect(await screen.findByDisplayValue("/picked/dir")).toBeInTheDocument();
      expect(pickDirectory).toHaveBeenCalledTimes(1);
    } finally {
      delete (window as unknown as { minihnsDesktop?: unknown }).minihnsDesktop;
    }

    cleanup();
    render(<NewWorkspacePanel />);
    expect(screen.queryByTestId("new-workspace-pick")).toBeNull();
    // 浏览器里仍能手填。
    expect(screen.getByTestId("new-workspace-path")).toBeInTheDocument();
  });
});
