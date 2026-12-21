// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import SessionSidebar from "../../src/components/SessionSidebar";
import type { EventRecord } from "../../src/core/events";
import type { Workspace } from "../../src/core/workspaces";
import { useAppStore } from "../../src/stores/app";
import type { SessionEntry } from "../../src/runtime/types";

const spies = vi.hoisted(() => ({
  requestCreateSession: vi.fn(),
  listSessions: vi.fn(),
  listCommands: vi.fn(),
  loadSnapshot: vi.fn(),
  connectLiveSession: vi.fn(),
  replayHistory: vi.fn(),
  requestDeleteSession: vi.fn(),
}));

vi.mock("../../src/runtime/controller", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../src/runtime/controller")>();
  return { ...actual, ...spies };
});

beforeEach(() => {
  spies.requestCreateSession.mockReset().mockResolvedValue({ session_id: "s1", cursor: 0 });
  spies.listSessions.mockReset().mockResolvedValue([]);
  spies.listCommands.mockReset().mockResolvedValue({ commands: [] });
  spies.loadSnapshot.mockReset().mockResolvedValue(null);
  spies.connectLiveSession.mockReset().mockResolvedValue(undefined);
  spies.requestDeleteSession.mockReset().mockResolvedValue(undefined);
});

function entry(overrides: Partial<SessionEntry> = {}): SessionEntry {
  return {
    session_id: overrides.session_id ?? "a".repeat(32),
    title: overrides.title ?? "一个会话",
    status: overrides.status ?? "idle",
    workspace: overrides.workspace ?? "/w",
    created_at: overrides.created_at ?? new Date().toISOString(),
    last_seq: 0,
    turns: overrides.turns ?? 0,
    parent_session_id: null,
    depth: 0,
  };
}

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

function seedWorkspaces(): void {
  useAppStore.setState({
    workspaceState: {
      version: 1,
      workspaces: [workspace(), workspace({ id: "w2", path: "/w/b", title: "B" })],
      order: ["w1", "w2"],
    },
    workspacesLoaded: true,
    selectedWorkspaceId: null,
    workspaceErrors: {},
  });
}

afterEach(() => {
  cleanup();
  useAppStore.setState({
    sessions: [],
    sessionsLoaded: false,
    sessionsError: null,
    currentSessionId: null,
    projection: { lastSeq: -1, records: [], foldedTurns: 0 },
    decidedApprovals: new Set<string>(),
    workspaceState: { version: 1, workspaces: [], order: [] },
    selectedWorkspaceId: null,
    workspaceErrors: {},
    createError: null,
  });
});

function record(type: string, seq: number, payload: Record<string, unknown> = {}): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "a".repeat(32),
    seq,
    ts: "2026-12-13T00:00:00Z",
    payload,
  };
}

describe("会话状态语义", () => {
  it("行 title 含状态文案与标题", () => {
    useAppStore.setState({ sessions: [entry({ session_id: "a1" })], sessionsLoaded: true });
    render(<SessionSidebar />);
    expect(screen.getByTestId("session-item-a1").getAttribute("title")).toBe("空闲 · 一个会话");
  });

  it("当前会话未闭合审批压过 running", () => {
    useAppStore.setState({
      sessions: [entry({ session_id: "a".repeat(32), title: "等审批", status: "running" })],
      sessionsLoaded: true,
      currentSessionId: "a".repeat(32),
      projection: {
        lastSeq: 1,
        records: [record("approval/request", 1, { tool_call_id: "c1", name: "write", args: {} })],
        foldedTurns: 0,
      },
    });
    render(<SessionSidebar />);

    const dot = screen.getByTestId(`session-status-${"a".repeat(32)}`);
    expect(dot).toHaveAttribute("data-tone", "pending");
    expect(dot.className).toContain("bg-amber-400");
    expect(screen.getByTestId(`session-status-label-${"a".repeat(32)}`)).toHaveTextContent("等待审批");
  });

  it("已结束优先于待决", () => {
    useAppStore.setState({
      sessions: [entry({ session_id: "a".repeat(32), status: "ended" })],
      sessionsLoaded: true,
      currentSessionId: "a".repeat(32),
      projection: {
        lastSeq: 1,
        records: [record("approval/request", 1, { tool_call_id: "c1", name: "write", args: {} })],
        foldedTurns: 0,
      },
    });
    render(<SessionSidebar />);
    expect(screen.getByTestId(`session-status-${"a".repeat(32)}`)).toHaveAttribute(
      "data-tone",
      "ended",
    );
  });

  it("非当前会话不推断待决", () => {
    useAppStore.setState({
      sessions: [
        entry({ session_id: "a1", status: "running" }),
        entry({ session_id: "a".repeat(32), status: "running" }),
      ],
      sessionsLoaded: true,
      currentSessionId: "a".repeat(32),
      projection: {
        lastSeq: 1,
        records: [record("approval/request", 1, { tool_call_id: "c1", name: "write", args: {} })],
        foldedTurns: 0,
      },
    });
    render(<SessionSidebar />);
    const dot = screen.getByTestId("session-status-a1");
    expect(dot).toHaveAttribute("data-tone", "running");
    expect(dot.className).toContain("bg-sky-400");
  });
});

describe("会话项菜单", () => {
  it("图标化入口、复制完整 id 后关闭菜单，且不再有文字关闭按钮", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    const id = "a".repeat(32);
    useAppStore.setState({
      sessions: [entry({ session_id: id, title: "多轮任务" })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    const trigger = screen.getByTestId(`session-menu-${id}`);
    expect(trigger.getAttribute("aria-label")).toBe("「多轮任务」会话菜单");
    expect(trigger.getAttribute("title")).toBe("「多轮任务」会话菜单");
    expect(screen.queryByTestId(`session-close-${id}`)).toBeNull();

    fireEvent.click(trigger);
    fireEvent.click(screen.getByTestId(`session-menu-copy-${id}`));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(id));
    expect(screen.queryByTestId(`session-menu-panel-${id}`)).toBeNull();
  });

  it("关闭会话需二次确认；已结束行菜单只有复制", () => {
    const id = "a".repeat(32);
    const ended = "b".repeat(32);
    useAppStore.setState({
      sessions: [entry({ session_id: id }), entry({ session_id: ended, status: "ended" })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId(`session-menu-${id}`));
    expect(screen.getByTestId(`session-menu-close-${id}`)).toBeInTheDocument();
    fireEvent.click(screen.getByTestId(`session-menu-close-${id}`));
    expect(spies.requestDeleteSession).not.toHaveBeenCalled();
    expect(screen.getByTestId(`delete-confirm-${id}`)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId(`session-menu-${ended}`));
    expect(screen.queryByTestId(`session-menu-close-${ended}`)).toBeNull();
    expect(screen.getByTestId(`session-menu-copy-${ended}`)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId(`delete-confirm-yes-${id}`));
    return waitFor(() => expect(spies.requestDeleteSession).toHaveBeenCalledWith(id));
  });

  it("Esc 关闭菜单，再次点触发器也关闭，同一时刻只开一个", () => {
    const first = "a".repeat(32);
    const second = "b".repeat(32);
    useAppStore.setState({
      sessions: [entry({ session_id: first }), entry({ session_id: second })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId(`session-menu-${first}`));
    fireEvent.click(screen.getByTestId(`session-menu-${second}`));
    expect(screen.queryByTestId(`session-menu-panel-${first}`)).toBeNull();
    expect(screen.getByTestId(`session-menu-panel-${second}`)).toBeInTheDocument();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId(`session-menu-panel-${second}`)).toBeNull();

    fireEvent.click(screen.getByTestId(`session-menu-${second}`));
    fireEvent.click(screen.getByTestId(`session-menu-${second}`));
    expect(screen.queryByTestId(`session-menu-panel-${second}`)).toBeNull();
  });
});

describe("SessionSidebar 列表信息", () => {
  it("会话行无 turns 徽标、单行 28px，时间与菜单同槽互换", () => {
    const withTurns = entry({ session_id: "b".repeat(32), turns: 3, title: "多轮任务" });
    const fresh = entry({ session_id: "c".repeat(32), turns: 0, title: "新会话" });
    useAppStore.setState({ sessions: [withTurns, fresh], sessionsLoaded: true });

    render(<SessionSidebar />);

    expect(screen.queryByTestId(`session-turns-${withTurns.session_id}`)).toBeNull();
    expect(screen.queryByTestId(`session-turns-${fresh.session_id}`)).toBeNull();
    const time = screen.getByTestId(`session-time-${withTurns.session_id}`);
    expect(time).toHaveTextContent("刚刚");
    expect(time.className.split(" ")).not.toContain("invisible");
    expect(time.className).toContain("group-hover/session:invisible");
    expect(time.className).toContain("group-focus-within/session:invisible");
    const anchor = screen.getByTestId(`session-menu-anchor-${withTurns.session_id}`);
    expect(anchor.className.split(" ")).toContain("invisible");
    expect(anchor.className).toContain("group-hover/session:visible");
    expect(anchor.className).toContain("group-focus-within/session:visible");
    expect(screen.getByTestId(`session-menu-${withTurns.session_id}`)).toHaveAttribute(
      "aria-label",
      "「多轮任务」会话菜单",
    );
    const root = screen
      .getByTestId(`session-time-${withTurns.session_id}`)
      .closest("[data-session-menu-root]");
    expect(root?.className).not.toContain("bg-surface-raised");
    expect(root?.className).toContain("hover:bg-surface-hover");
    expect(root?.className).toContain("focus-within:bg-surface-hover");
    const row = root?.querySelector("[data-row-part='content']");
    expect(row?.className).toContain("min-h-7");
    expect(row?.className).toContain("px-1.5");
    expect(screen.getByTestId(`session-item-${withTurns.session_id}`).getAttribute("title")).toContain(
      "多轮任务",
    );
  });

  it("首次加载显示加载文案，加载完为空才显示暂无会话", () => {
    useAppStore.setState({ sessions: [], sessionsLoaded: false });
    const { unmount } = render(<SessionSidebar />);
    expect(screen.getByTestId("sessions-loading")).toHaveTextContent("正在加载会话…");
    unmount();

    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);
    expect(screen.queryByTestId("sessions-loading")).toBeNull();
    expect(screen.getByText("暂无会话")).toBeInTheDocument();
  });
});

describe("工作区分组与组头", () => {
  it("默认「最近更新」：分组按最新会话排，「未分组」恒在末，组内倒序", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [
        entry({ session_id: "a1", workspace: "/w/a", created_at: "2026-12-13T01:00:00Z" }),
        entry({ session_id: "a2", workspace: "/w/a/", created_at: "2026-12-13T02:00:00Z" }),
        entry({ session_id: "b1", workspace: "/w/b", created_at: "2026-12-13T03:00:00Z" }),
        entry({ session_id: "u1", workspace: "/elsewhere", created_at: "2026-12-13T04:00:00Z" }),
      ],
      sessionsLoaded: true,
    });

    render(<SessionSidebar />);

    const groups = screen.getAllByTestId("session-group");
    // 最近更新：/w/b 的最新会话比 /w/a 新；「未分组」恒在末。
    expect(groups.map((group) => group.getAttribute("data-workspace"))).toEqual([
      "/w/b",
      "/w/a",
      "",
    ]);
    expect(groups[0]?.hasAttribute("data-ungrouped")).toBe(false);
    expect(groups[2]?.getAttribute("data-ungrouped")).toBe("true");
    const aItems = within(groups[1]!).getAllByTestId(/^session-item-/);
    expect(aItems.map((item) => item.getAttribute("data-session-id"))).toEqual(["a2", "a1"]);
  });

  it("视图菜单：分组方式、排序方式与归档筛选都真的生效", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [
        entry({ session_id: "a1", workspace: "/w/a", created_at: "2026-12-13T01:00:00Z" }),
        entry({ session_id: "a2", workspace: "/w/a", created_at: "2026-12-13T02:00:00Z" }),
        entry({ session_id: "b1", workspace: "/w/b", created_at: "2026-12-13T03:00:00Z" }),
      ],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    const openMenu = () => fireEvent.click(screen.getByTestId("group-view-toggle"));
    const workspaces = () =>
      screen.getAllByTestId("session-group").map((group) => group.getAttribute("data-workspace"));

    // 默认与图 2 一致：按工作区 / 最近更新 / 隐藏已归档。
    openMenu();
    expect(screen.getByTestId("view-mode-grouped")).toHaveAttribute("aria-checked", "true");
    expect(screen.getByTestId("view-sort-recent")).toHaveAttribute("aria-checked", "true");
    expect(screen.getByTestId("view-filter-hide")).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByTestId("view-sort-manual"));

    // 手动排序：分组回到工作区顺序，组内按创建先后。
    expect(workspaces()).toEqual(["/w/a", "/w/b", ""]);
    const first = within(screen.getAllByTestId("session-group")[0]!).getAllByTestId(/^session-item-/);
    expect(first.map((item) => item.getAttribute("data-session-id"))).toEqual(["a1", "a2"]);

    openMenu();
    fireEvent.click(screen.getByTestId("view-mode-flat"));
    expect(document.querySelector(".session-groups")).toHaveClass("is-flat");

    openMenu();
    fireEvent.click(screen.getByTestId("view-mode-tree"));
    expect(document.querySelector(".session-groups")).toHaveClass("is-tree");
    expect(screen.getAllByTestId("session-group")[0]?.getAttribute("data-depth")).toBe("1");

    // 归档是壳侧标记：归档后默认隐藏，「全部对话」看得到，「仅显示已归档」只剩它。
    fireEvent.click(screen.getByTestId("session-menu-a1"));
    fireEvent.click(screen.getByTestId("session-menu-archive-a1"));
    expect(screen.queryByTestId("session-item-a1")).toBeNull();

    openMenu();
    fireEvent.click(screen.getByTestId("view-filter-all"));
    expect(screen.queryByTestId("session-item-a1")).not.toBeNull();

    openMenu();
    fireEvent.click(screen.getByTestId("view-filter-only"));
    expect(screen.queryByTestId("session-item-a1")).not.toBeNull();
    expect(screen.queryByTestId("session-item-a2")).toBeNull();

    localStorage.removeItem("shell:archived:1");
  });

  it("非「未分组」的组头带新建会话「+」", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [entry({ session_id: "u1", workspace: "/elsewhere" })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    expect(screen.queryByTestId("workspace-new-session-ungrouped")).toBeNull();
    fireEvent.click(screen.getByTestId("workspace-new-session-w1"));
    expect(spies.requestCreateSession).toHaveBeenCalled();
  });

  it("组头 data-selected 随点选变化；点「未分组」清空选中", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [entry({ session_id: "u1", workspace: "/elsewhere" })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("workspace-select-w1"));
    expect(useAppStore.getState().selectedWorkspaceId).toBe("w1");

    fireEvent.click(screen.getByTestId("workspace-select-ungrouped"));
    expect(useAppStore.getState().selectedWorkspaceId).toBeNull();
  });

  it("「未分组」组头没有任何按钮，也不可折叠", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [entry({ session_id: "u1", workspace: "/elsewhere" })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    const ungrouped = screen
      .getAllByTestId("session-group")
      .find((group) => group.getAttribute("data-ungrouped") === "true")!;
    const header = within(ungrouped).getByTestId("workspace-select-ungrouped");
    expect(within(header.parentElement!).getAllByRole("button")).toEqual([header]);
    expect(screen.queryByTestId("new-session-in-ungrouped")).toBeNull();
    expect(screen.queryByTestId("workspace-menu-ungrouped")).toBeNull();

    const item = within(ungrouped).getByTestId("session-item-u1");
    fireEvent.click(header);
    fireEvent.click(header);
    expect(item).toBeVisible();
    expect(header).not.toHaveAttribute("aria-expanded");
  });

  it("工作区组头只有「…」菜单，可访问名与 title 非空", () => {
    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);

    expect(screen.queryByTestId("new-session-in-w1")).toBeNull();
    const menu = screen.getByTestId("workspace-menu-w1");
    expect(menu.getAttribute("aria-label")).toBeTruthy();
    expect(menu.getAttribute("title")).toBe(menu.getAttribute("aria-label"));
  });
});

describe("零表单新建与显示更多", () => {
  it("顶部「新会话」未选中工作区且未配默认目录时请求体无 workspace", async () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [],
      sessionsLoaded: true,
      settings: { ...useAppStore.getState().settings, defaults: { preset: "standard" } },
    });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("new-session-open"));

    await waitFor(() => expect(spies.requestCreateSession).toHaveBeenCalledTimes(1));
    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect("workspace" in body).toBe(false);
    expect(screen.queryByTestId("new-session-panel")).toBeNull();
  });

  it("未分组新建使用 settings.defaults.workspace", async () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [],
      sessionsLoaded: true,
      settings: {
        ...useAppStore.getState().settings,
        defaults: { preset: "standard", workspace: "/w/default" },
      },
    });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("new-session-open"));

    await waitFor(() => expect(spies.requestCreateSession).toHaveBeenCalledTimes(1));
    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(body.workspace).toBe("/w/default");
  });

  it("新建失败在标题行下显示 create-error", async () => {
    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true, createError: "INVALID_ARGUMENT: 不行" });
    render(<SessionSidebar />);

    expect(screen.getByTestId("create-error")).toHaveTextContent("INVALID_ARGUMENT");
  });

  it("顶部「新会话」选中有工作区时 body 含 workspace=<path>", async () => {
    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true, selectedWorkspaceId: "w2" });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("new-session-open"));

    await waitFor(() => expect(spies.requestCreateSession).toHaveBeenCalledTimes(1));
    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(body.workspace).toBe("/w/b");
  });

  it("新建会话只有顶部唯一入口，组头不再有「＋」", async () => {
    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);

    expect(screen.queryByTestId("new-session-in-w1")).toBeNull();
    fireEvent.click(screen.getByTestId("workspace-select-w1"));
    fireEvent.click(screen.getByTestId("new-session-open"));

    await waitFor(() => expect(spies.requestCreateSession).toHaveBeenCalledTimes(1));
    const body = spies.requestCreateSession.mock.calls[0]?.[0] as Record<string, unknown>;
    expect(body.workspace).toBe("/w/a");
    expect(useAppStore.getState().selectedWorkspaceId).toBe("w1");
  });

  it("每组首屏 5 条，点「显示更多」到 7，重挂载回到 5", () => {
    seedWorkspaces();
    const many = Array.from({ length: 7 }, (_, index) =>
      entry({
        session_id: `x${index}`,
        workspace: "/w/a",
        created_at: `2026-12-13T0${index}:00:00Z`,
      }),
    );
    useAppStore.setState({ sessions: many, sessionsLoaded: true });
    const first = render(<SessionSidebar />);

    expect(screen.getAllByTestId(/^session-item-/)).toHaveLength(5);
    fireEvent.click(screen.getByTestId("group-show-more-w1"));
    expect(screen.getAllByTestId(/^session-item-/)).toHaveLength(7);
    first.unmount();

    render(<SessionSidebar />);
    expect(screen.getAllByTestId(/^session-item-/)).toHaveLength(5);
  });
});

describe("工作区菜单与角标", () => {
  it("改名保留 id；移除只解绑且不发 DELETE", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [entry({ session_id: "a1", workspace: "/w/a" })],
      sessionsLoaded: true,
    });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("workspace-menu-w1"));
    fireEvent.click(screen.getByTestId("workspace-rename-w1"));
    fireEvent.change(screen.getByTestId("workspace-rename-input-w1"), {
      target: { value: "新名字" },
    });
    fireEvent.click(screen.getByTestId("workspace-rename-save-w1"));
    const renamed = useAppStore.getState().workspaceState.workspaces.find((item) => item.id === "w1");
    expect(renamed?.title).toBe("新名字");
    expect(renamed?.id).toBe("w1");

    fireEvent.click(screen.getByTestId("workspace-menu-w1"));
    fireEvent.click(screen.getByTestId("workspace-remove-w1"));
    expect(useAppStore.getState().workspaceState.workspaces.some((item) => item.id === "w1")).toBe(false);
    expect(spies.listSessions).not.toHaveBeenCalled();
    const groups = screen.getAllByTestId("session-group");
    expect(groups.at(-1)?.getAttribute("data-ungrouped")).toBe("true");
  });

  it("「设为默认工作区」写选中态；改默认值不换 id", () => {    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("workspace-menu-w1"));
    fireEvent.click(screen.getByTestId("workspace-set-default-w1"));
    expect(useAppStore.getState().selectedWorkspaceId).toBe("w1");

    fireEvent.click(screen.getByTestId("workspace-menu-w2"));
    fireEvent.click(screen.getByTestId("workspace-defaults-w2"));
    fireEvent.click(screen.getByTestId("workspace-defaults-preset-w2-readonly"));
    fireEvent.click(screen.getByTestId("workspace-defaults-save-w2"));
    const updated = useAppStore.getState().workspaceState.workspaces.find((item) => item.id === "w2");
    expect(updated?.defaults.preset).toBe("readonly");
    expect(updated?.id).toBe("w2");
  });

  it("父会话行下挂它的子会话行（一层、只读、不进工作区分组）", async () => {
    seedWorkspaces();
    const root = entry({ session_id: "c".repeat(32), title: "父会话", workspace: "/w/a" });
    const child = {
      ...entry({
        session_id: "d".repeat(32),
        title: "慢任务",
        workspace: "/w/a",
        status: "running",
      }),
      depth: 1,
      parent_session_id: root.session_id,
    };
    useAppStore.setState({ sessions: [root, child], currentSessionId: null });

    render(<SessionSidebar open />);

    const parentRow = screen.getByTestId(`session-item-${root.session_id}`);
    const childRow = screen.getByTestId(`session-item-${child.session_id}`);
    expect(childRow.dataset.subagent).toBe("true");
    expect(childRow.dataset.status).toBe("running");
    expect(childRow.textContent).toContain("慢任务");
    // 同一组内、紧跟在父行之后；分组计数只数根会话。
    const group = parentRow.closest('[data-testid="session-group"]') as HTMLElement;
    expect(group.contains(childRow)).toBe(true);
    expect(parentRow.nextElementSibling).toBe(childRow);
    expect(within(group).getByText("1")).toBeTruthy();

    fireEvent.click(childRow);
    await waitFor(() => expect(useAppStore.getState().currentSessionId).toBe(child.session_id));
  });

  it("宿主未允许完全访问时组头出现回落角标", () => {
    useAppStore.setState({
      workspaceState: {
        version: 1,
        workspaces: [workspace({ defaults: { preset: "full" } })],
        order: ["w1"],
      },
      selectedWorkspaceId: null,
      workspaceErrors: {},
      sessions: [],
      sessionsLoaded: true,
      health: { protocol: 1, capabilities: { allow_danger_full_access: false, allow_auto_approval: false, max_sessions: 4, queue_depth: 10, approval_timeout_seconds: 300 } },
    });
    render(<SessionSidebar />);

    const badge = screen.getByTestId("workspace-fallback-w1");
    expect(badge.getAttribute("title")).toContain("完全访问未开放");
  });

  it("workspaceErrors 挂在组头且 title 给原因", () => {
    seedWorkspaces();
    useAppStore.setState({
      sessions: [],
      sessionsLoaded: true,
      workspaceErrors: { w1: "宿主拒绝了这次创建请求：workspace 固定" },
    });
    render(<SessionSidebar />);

    const badge = screen.getByTestId("workspace-error-w1");
    expect(badge.getAttribute("title")).toContain("workspace 固定");
  });
});

describe("工作区入口补全", () => {
  it("侧栏「新建工作区」入口在已有工作区时仍可用，且已知工作区下拉可选", () => {
    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("new-workspace-open"));
    expect(screen.getByTestId("new-workspace-panel")).toBeInTheDocument();

    fireEvent.change(screen.getByTestId("new-workspace-known"), { target: { value: "/w/b" } });
    expect(screen.getByTestId("new-workspace-path")).toHaveValue("/w/b");
  });

  it("改默认值可改 model，留空表示回落全局默认", () => {
    seedWorkspaces();
    useAppStore.setState({ sessions: [], sessionsLoaded: true });
    render(<SessionSidebar />);

    fireEvent.click(screen.getByTestId("workspace-menu-w2"));
    fireEvent.click(screen.getByTestId("workspace-defaults-w2"));
    fireEvent.change(screen.getByTestId("workspace-defaults-model-w2"), {
      target: { value: "mock-next-model" },
    });
    fireEvent.click(screen.getByTestId("workspace-defaults-save-w2"));

    const updated = useAppStore.getState().workspaceState.workspaces.find((item) => item.id === "w2");
    expect(updated?.defaults.model).toBe("mock-next-model");
  });
});
