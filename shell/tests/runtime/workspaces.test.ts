// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Workspace, WorkspaceState } from "../../src/core/workspaces";
import { loadWorkspaces, saveWorkspaces } from "../../src/runtime/prefs";

const KEY = "shell:workspaces:1";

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

describe("workspace prefs", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("缺键返回空集合", () => {
    expect(loadWorkspaces()).toEqual({ version: 1, workspaces: [], order: [] });
  });

  it("坏 JSON / 错版本整体回落空集合", () => {
    localStorage.setItem(KEY, "{not json");
    expect(loadWorkspaces().workspaces).toEqual([]);

    localStorage.setItem(KEY, JSON.stringify({ version: 2, workspaces: [workspace()], order: ["w1"] }));
    expect(loadWorkspaces()).toEqual({ version: 1, workspaces: [], order: [] });
  });

  it("相对路径与越界 preset 的条目被丢弃", () => {
    localStorage.setItem(
      KEY,
      JSON.stringify({
        version: 1,
        workspaces: [
          workspace({ id: "ok", path: "/w/ok" }),
          workspace({ id: "rel", path: "./w" }),
          workspace({
            id: "wild",
            path: "/w/wild",
            defaults: { preset: "wild" } as unknown as Workspace["defaults"],
          }),
        ],
        order: ["ok", "rel", "wild"],
      }),
    );
    const state = loadWorkspaces();
    expect(state.workspaces.map((item) => item.id)).toEqual(["ok"]);
    expect(state.order).toEqual(["ok"]);
  });

  it("order 修复：丢弃不存在的 id，缺失的工作区追加到尾部", () => {
    localStorage.setItem(
      KEY,
      JSON.stringify({
        version: 1,
        workspaces: [workspace({ id: "w1" }), workspace({ id: "w2", path: "/w/b" })],
        order: ["ghost", "w2"],
      }),
    );
    expect(loadWorkspaces().order).toEqual(["w2", "w1"]);
  });

  it("lastSelectedWorkspaceId 指向不存在的工作区时丢弃", () => {
    localStorage.setItem(
      KEY,
      JSON.stringify({
        version: 1,
        workspaces: [workspace()],
        order: ["w1"],
        lastSelectedWorkspaceId: "ghost",
      }),
    );
    expect(loadWorkspaces().lastSelectedWorkspaceId).toBeUndefined();
  });

  it("合法值读写往返", () => {
    const state: WorkspaceState = {
      version: 1,
      workspaces: [
        workspace({
          defaults: {
            preset: "readonly",
            profile: "p",
            provider: "mock",
            model: "m",
            fixture: "a.json",
            max_steps: 8,
            window: 1000,
            reserve: 100,
          },
        }),
      ],
      order: ["w1"],
      lastSelectedWorkspaceId: "w1",
    };
    saveWorkspaces(state);
    expect(loadWorkspaces()).toEqual(state);
  });

  it("setItem 抛错不抛", () => {
    const spy = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("quota");
    });
    expect(() => saveWorkspaces({ version: 1, workspaces: [], order: [] })).not.toThrow();
    spy.mockRestore();
  });
});
