// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

function ready(
  records: EventRecord[],
  capabilities: { danger?: boolean; auto?: boolean } = {},
): void {
  useAppStore.setState({
    phase: "ready",
    health: {
      protocol: 1,
      features: [],
      capabilities: {
        allow_danger_full_access: capabilities.danger ?? false,
        allow_auto_approval: capabilities.auto ?? false,
        max_sessions: 4,
        queue_depth: 1,
        approval_timeout_seconds: 5,
      },
    },
    sessions: [
      {
        session_id: "s1",
        title: "s1",
        status: "idle",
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
    permissionSwitch: null,
    permissionError: null,
  });
}

function stubFetch(permissionResponse: () => Response): ReturnType<typeof vi.fn> {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes("/commands?")) {
      return Promise.resolve(
        new Response(JSON.stringify({ commands: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }
    if (url.endsWith("/permission")) return Promise.resolve(permissionResponse());
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function permissionOk(sandbox: string, approval: string, cursor: number): Response {
  return new Response(
    JSON.stringify({
      permission: { sandbox, approval },
      applies: "next_turn",
      cursor,
    }),
    { status: 200, headers: { "Content-Type": "application/json" } },
  );
}

const start = (sandbox = "workspace-write", approval = "ask") =>
  event(0, "session/start", { sandbox, approval });

describe("composer 权限控件", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({
      currentSessionId: null,
      projection: initialProjection,
      sessions: [],
      permissionSwitch: null,
      permissionError: null,
    });
  });

  it("显示当前模式，点击当前项只关闭下拉、不发请求", async () => {
    const fetchMock = stubFetch(() => permissionOk("read-only", "ask", 3));
    ready([
      start(),
      event(1, "turn/start", { turn_id: "s1", sandbox: "workspace-write", approval: "ask" }),
      event(2, "turn/start", { turn_id: "s2", sandbox: "read-only", approval: "ask" }),
    ]);

    render(<Composer />);
    expect(await screen.findByTestId("permission-label")).toHaveTextContent("只读");

    fireEvent.click(screen.getByTestId("permission-select"));
    const options = screen.getAllByTestId("permission-option");
    expect(options.map((item) => item.getAttribute("data-mode"))).toEqual([
      "readonly",
      "standard",
      "full",
    ]);
    const active = options.filter((item) => item.getAttribute("data-active") === "true");
    expect(active).toHaveLength(1);
    expect(active[0]).toHaveAttribute("data-mode", "readonly");

    fireEvent.click(active[0]!);
    await waitFor(() => expect(screen.queryByTestId("permission-menu")).not.toBeInTheDocument());
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/permission"))).toBe(false);
  });

  it("已结束会话禁用控件并给出原因", () => {
    stubFetch(() => permissionOk("workspace-write", "ask", 1));
    ready([start()]);
    useAppStore.setState((state) => ({
      sessions: state.sessions.map((session) => ({ ...session, status: "ended" as const })),
    }));

    render(<Composer />);
    const control = screen.getByTestId("permission-select");
    expect(control).toBeDisabled();
    expect(control).toHaveAttribute(
      "title",
      "会话已结束：无法切换权限（权限：工作区可写）",
    );
  });

  it("切换到只读发出两条轴，并在新 turn/start 之前标待生效", async () => {
    const fetchMock = stubFetch(() => permissionOk("read-only", "ask", 2));
    ready([
      start(),
      event(1, "turn/start", { turn_id: "s1", sandbox: "workspace-write", approval: "ask" }),
    ]);

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("permission-select"));
    fireEvent.click(screen.getAllByTestId("permission-option")[0]!);

    await waitFor(() => expect(screen.getByTestId("permission-pending")).toBeInTheDocument());
    expect(screen.getByTestId("permission-label")).toHaveTextContent("只读");
    const posted = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/permission"));
    expect(JSON.parse(String(posted?.[1] && (posted[1] as RequestInit).body))).toEqual({
      sandbox: "read-only",
      approval: "ask",
    });

    useAppStore.setState((state) => ({
      projection: {
        ...state.projection,
        records: [
          ...state.projection.records,
          event(3, "turn/start", { turn_id: "s2", sandbox: "read-only", approval: "ask" }),
        ],
      },
    }));
    await waitFor(() =>
      expect(screen.queryByTestId("permission-pending")).not.toBeInTheDocument(),
    );
  });

  it("切换失败显示人话并保留原值，不显示待生效", async () => {
    stubFetch(
      () =>
        new Response(
          JSON.stringify({
            error: {
              code: "PERMISSION_UNAVAILABLE",
              detail: "宿主拒绝了这次权限切换",
            },
          }),
          { status: 400, headers: { "Content-Type": "application/json" } },
        ),
    );
    ready([
      start(),
      event(1, "turn/start", { turn_id: "s1", sandbox: "workspace-write", approval: "ask" }),
    ]);

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("permission-select"));
    fireEvent.click(screen.getAllByTestId("permission-option")[0]!);

    expect(await screen.findByTestId("permission-error")).toHaveTextContent(
      "宿主拒绝了这次权限切换",
    );
    expect(screen.getByTestId("permission-label")).toHaveTextContent("工作区可写");
    expect(screen.queryByTestId("permission-pending")).not.toBeInTheDocument();
  });

  it("完全访问先弹风险确认：勾选前不能确认，取消不发请求", async () => {
    const fetchMock = stubFetch(() => permissionOk("danger-full-access", "auto", 2));
    ready(
      [
        start(),
        event(1, "turn/start", { turn_id: "s1", sandbox: "workspace-write", approval: "ask" }),
      ],
      { danger: true, auto: true },
    );

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("permission-select"));
    fireEvent.click(screen.getAllByTestId("permission-option")[2]!);

    expect(await screen.findByTestId("permission-confirm")).toBeInTheDocument();
    expect(screen.getByTestId("permission-confirm-ok")).toBeDisabled();
    fireEvent.click(screen.getByTestId("permission-confirm-cancel"));
    await waitFor(() => expect(screen.queryByTestId("permission-confirm")).not.toBeInTheDocument());
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/permission"))).toBe(false);

    fireEvent.click(screen.getByTestId("permission-select"));
    fireEvent.click(screen.getAllByTestId("permission-option")[2]!);
    fireEvent.click(await screen.findByTestId("permission-confirm-check"));
    fireEvent.click(screen.getByTestId("permission-confirm-ok"));

    await waitFor(() => expect(screen.getByTestId("permission-pending")).toBeInTheDocument());
    const posted = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/permission"));
    expect(JSON.parse(String((posted?.[1] as RequestInit).body))).toEqual({
      sandbox: "danger-full-access",
      approval: "auto",
    });
  });

  it("宿主未双开时完全访问项禁用并点名缺的启动开关", async () => {
    stubFetch(() => permissionOk("workspace-write", "ask", 1));
    ready([start()], { danger: true, auto: false });

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("permission-select"));
    const full = screen.getAllByTestId("permission-option")[2]!;
    expect(full).toBeDisabled();
    expect(full.getAttribute("title")).toContain("--allow-auto-approval");
    expect(full.getAttribute("title")).not.toContain("--allow-danger-full-access");
    expect(screen.getByTestId("permission-full-reason")).toHaveTextContent("--allow-auto-approval");
  });

  it("宿主双开时完全访问项可选", async () => {
    stubFetch(() => permissionOk("workspace-write", "ask", 1));
    ready([start()], { danger: true, auto: true });

    render(<Composer />);
    fireEvent.click(await screen.findByTestId("permission-select"));
    expect(screen.getAllByTestId("permission-option")[2]!).not.toBeDisabled();
    expect(screen.queryByTestId("permission-full-reason")).not.toBeInTheDocument();
  });

  it("模型与权限控件共用同一个 chip 形态", async () => {
    stubFetch(() => permissionOk("workspace-write", "ask", 1));
    ready([
      start(),
      event(1, "model/request", { step_id: "t1", provider: "mock", window: 128000, reserve: 8192 }),
    ]);

    render(<Composer />);
    const model = await screen.findByTestId("model-select");
    const permission = screen.getByTestId("permission-select");
    expect(permission.className).toBe(model.className);
    expect(permission.className).toContain("chip");
    expect(permission.className).not.toContain("border-");
    const icon = permission.querySelector("svg");
    expect(icon).toHaveAttribute("width", "16");
  });
});
