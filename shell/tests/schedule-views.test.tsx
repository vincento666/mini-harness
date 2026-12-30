// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import SchedulePane from "../src/components/schedule/SchedulePane";
import { initialProjection } from "../src/core/reduce";
import { useAppStore } from "../src/stores/app";
import { useScheduleStore } from "../src/stores/schedule";
const base = { id: "T1", title: "旧", kind: "task", projectId: "personal", status: "planned", plainDate: "2026-12-22", version: 1 };
const fixture = { today: "2026-12-25", rangeStart: "2026-12-21", rangeEnd: "2027-01-17", projects: [{ id: "personal", title: "个人" }, { id: "p1", title: "团队" }], stages: [{ id: "s1", title: "准备" }], items: [base, { ...base, id: "T2", title: "验收", kind: "time_block", refTaskId: "T1", plainDate: "2026-12-23", startsAt: "09:00", endsAt: "10:00", estimatedMinutes: 45, version: 3, actualMinutes: 0 }, { ...base, id: "T3", title: "待排期", plainDate: null }], activeTimer: null };
const json = (body: unknown, status = 200, revision = 5) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "X-Schedule-Epoch": "e1", "X-Schedule-Revision": String(revision) } });
let calls: Array<{ url: string; init?: RequestInit }> = [];
const putBody = (index: number) => JSON.parse(String(calls.filter((c) => c.url.endsWith("/api/schedule/items/T1") && c.init?.method === "PUT")[index]?.init?.body)) as Record<string, unknown>;
beforeEach(() => {
  calls = []; localStorage.clear();
  useScheduleStore.setState({ open: false, epoch: null, revision: 0, today: "", items: [], projects: [], stages: [], selectedId: null, undoStack: [], error: null, view: "matrix", calMode: "month", scope: "mine", inboxOpen: false, activeTimer: null });
  useAppStore.setState({ rightRailOpen: false, rightRailTab: "file", currentSessionId: null, projection: initialProjection });
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input); calls.push({ url, init });
    if (url.endsWith("/api/schedule/state")) return Promise.resolve(json(fixture));
    if (url.endsWith("/api/schedule/events")) return Promise.resolve(new Response(new ReadableStream({ start(c) { init?.signal?.addEventListener("abort", () => { try { c.close(); } catch { /* closed */ } }); } }), { status: 200, headers: { "Content-Type": "text/event-stream" } }));
    if (url.endsWith("/api/schedule/timer/start")) return Promise.resolve(json({ activeTimer: { itemId: "T2", mode: "countdown", paused: false } }, 200, 6));
    if (url.endsWith("/api/schedule/timer/stop")) return Promise.resolve(json({ activeTimer: null, item: { ...base, id: "T2", title: "验收", kind: "time_block", refTaskId: "T1", plainDate: "2026-12-23", startsAt: "09:00", endsAt: "10:00", estimatedMinutes: 45, actualMinutes: 30, version: 4 } }, 200, 7));
    if (url.includes("/api/schedule/timer/")) return Promise.resolve(json({ activeTimer: { itemId: "T2", mode: "countdown", paused: true } }, 200, 6));
    if (url.endsWith("/api/schedule/items") && init?.method === "POST") { const body = JSON.parse(String(init.body)) as Record<string, unknown>; return Promise.resolve(json({ item: { ...base, id: "T5", ...body, version: 1 } }, 201, 6)); }
    const putMatch = url.match(/\/api\/schedule\/items\/([^/]+)$/);
    if (putMatch && init?.method === "PUT") { const body = JSON.parse(String(init.body)) as Record<string, unknown>; const id = decodeURIComponent(putMatch[1] ?? ""); const current = fixture.items.find((x) => x.id === id) ?? base; const response: Record<string, unknown> = { ...current, ...body, id, version: (current.version ?? 1) + 1 }; for (const key of ["plainDate", "endsDate", "startsAt", "endsAt"]) if (body[key] === null) delete response[key]; return Promise.resolve(body.title === "冲突" ? json({ error: "conflict", errorDetail: { code: "SCHEDULE_VERSION_CONFLICT", detail: "stale" } }, 409) : json({ item: response }, 200, 6)); }
    return Promise.resolve(json({ error: "unexpected" }, 500));
  }));
});
afterEach(() => { cleanup(); useScheduleStore.getState().disconnect(); vi.unstubAllGlobals(); });
describe("schedule A2 views and writes", () => {
  it("五视图切换、验收标记与看板列", async () => {
    render(<SchedulePane />);
    await waitFor(() => expect(screen.getByTestId("schedule-item-T2")).toBeInTheDocument());
    expect(screen.getByTestId("schedule-item-T2")).toHaveAttribute("data-kind", "review"); expect(screen.getByTestId("schedule-item-T2")).toHaveTextContent("✦");
    for (const view of ["calendar", "gantt", "table", "board"]) { fireEvent.click(screen.getByTestId(`schedule-view-${view}`)); expect(useScheduleStore.getState().view).toBe(view); }
    expect(screen.getByTestId("board-col-s1")).toHaveTextContent("准备"); expect(screen.getByTestId("board-col-none")).toHaveTextContent("未归类");
    fireEvent.click(screen.getByTestId("schedule-view-calendar")); expect(screen.getByTestId("schedule-calendar-month")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("schedule-cal-week")); expect(screen.getByTestId("schedule-calendar-week")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("schedule-cal-timeline")); expect(screen.getByTestId("schedule-calendar-timeline")).toBeInTheDocument();
  });
  it("检查器写入带 expectedVersion，409 保留本地编辑，撤销补偿写", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T1")).toBeInTheDocument()); fireEvent.click(screen.getByTestId("schedule-item-T1"));
    const title = screen.getByTestId("inspector-title"); fireEvent.change(title, { target: { value: "新标题" } }); fireEvent.blur(title);
    await waitFor(() => expect(useScheduleStore.getState().items.find((x) => x.id === "T1")?.title).toBe("新标题")); expect(putBody(0)).toMatchObject({ title: "新标题", expectedVersion: 1 });
    fireEvent.click(screen.getByTestId("schedule-undo")); await waitFor(() => expect(useScheduleStore.getState().items.find((x) => x.id === "T1")?.title).toBe("旧")); expect(putBody(1)).toMatchObject({ title: "旧", expectedVersion: 2 });
    fireEvent.change(title, { target: { value: "冲突" } }); fireEvent.blur(title);
    await waitFor(() => expect(screen.getByTestId("schedule-error")).toHaveTextContent("SCHEDULE_VERSION_CONFLICT")); expect(title).toHaveValue("冲突");
  });
  it("计时开始/暂停/停止回写 actualMinutes", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T2")).toBeInTheDocument()); fireEvent.click(screen.getByTestId("schedule-item-T2"));
    fireEvent.click(screen.getByTestId("timer-start")); await waitFor(() => expect(screen.getByTestId("schedule-timer-active")).toBeInTheDocument());
    expect(calls.some((c) => c.url.endsWith("/api/schedule/timer/start") && JSON.parse(String(c.init?.body)).itemId === "T2")).toBe(true);
    fireEvent.click(screen.getByTestId("timer-toggle")); await waitFor(() => expect(screen.getByTestId("timer-toggle")).toHaveTextContent("继续计时"));
    fireEvent.click(screen.getByTestId("timer-stop")); await waitFor(() => expect(useScheduleStore.getState().activeTimer).toBeNull());
    expect(useScheduleStore.getState().items.find((x) => x.id === "T2")?.actualMinutes).toBe(30);
  });
  it("openScheduleItem 打开日程助手并定位右栏条目", () => {
    useAppStore.getState().openScheduleItem("T2");
    expect(useScheduleStore.getState()).toMatchObject({ open: true, selectedId: "T2" }); expect(useAppStore.getState()).toMatchObject({ rightRailOpen: true, rightRailTab: "schedule" });
  });
  it("新建节点 + 提交 POST，更多工具占位可点击提示", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T1")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("schedule-new-node"));
    expect(screen.getByTestId("schedule-new-node-dialog")).toBeInTheDocument();
    fireEvent.change(screen.getByTestId("new-node-title-input"), { target: { value: "新节点 A" } });
    fireEvent.click(screen.getByTestId("new-node-submit"));
    await waitFor(() => expect(useScheduleStore.getState().items.some((x) => x.title === "新节点 A")).toBe(true));
    expect(calls.some((c) => c.url.endsWith("/api/schedule/items") && c.init?.method === "POST" && JSON.parse(String(c.init.body)).title === "新节点 A")).toBe(true);
    await waitFor(() => expect(screen.queryByTestId("schedule-new-node-dialog")).not.toBeInTheDocument());
    fireEvent.click(screen.getByTestId("schedule-more"));
    expect(screen.getByTestId("schedule-more-menu")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("schedule-more-import"));
    expect(screen.getByTestId("schedule-notice")).toHaveTextContent("导入");
  });
  it("矩阵视图前移/后移一周与今天", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("matrix-day-2026-12-21")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("matrix-next"));
    expect(screen.getByTestId("matrix-day-2026-12-28")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("matrix-prev")); fireEvent.click(screen.getByTestId("matrix-prev"));
    expect(screen.getByTestId("matrix-day-2026-12-14")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("matrix-today"));
    expect(screen.getByTestId("matrix-day-2026-12-21")).toBeInTheDocument();
  });
  it("收件箱排今天/排明天写入 plainDate", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T1")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("schedule-inbox")); await waitFor(() => expect(screen.getByTestId("inbox-item-T3")).toBeInTheDocument());
    expect(screen.getByTestId("inbox-today-T3")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("inbox-tomorrow-T3"));
    await waitFor(() => expect(useScheduleStore.getState().items.find((x) => x.id === "T3")?.plainDate).toBe("2026-12-26"));
    expect(JSON.parse(String(calls.find((c) => c.url.endsWith("/api/schedule/items/T3") && c.init?.method === "PUT")?.init?.body))).toMatchObject({ plainDate: "2026-12-26" });
  });
  it("检查器仅 time_block 可填入时段；回收收件箱后 UI 即时更新", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T1")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("schedule-item-T1"));
    expect(screen.getByTestId("inspector-fill-block")).toBeDisabled();
    expect(screen.getByTestId("inspector-fill-block")).toHaveAttribute("title", "仅时间块（time_block）可填入时段");
    fireEvent.click(screen.getByTestId("inspector-fill-block"));
    expect(calls.some((c) => c.url.includes("/api/schedule/items/") && c.init?.method === "PUT")).toBe(false);
    fireEvent.click(screen.getByTestId("schedule-item-T2"));
    expect(screen.getByTestId("inspector-fill-block")).toBeEnabled();
    fireEvent.click(screen.getByTestId("inspector-fill-block"));
    await waitFor(() => expect(useScheduleStore.getState().items.find((x) => x.id === "T2")?.endsAt).toBe("09:45"));
    expect(JSON.parse(String(calls.find((c) => c.url.endsWith("/api/schedule/items/T2") && c.init?.method === "PUT")?.init?.body))).toMatchObject({ startsAt: "09:00", endsAt: "09:45" });
    fireEvent.click(screen.getByTestId("inspector-to-inbox"));
    await waitFor(() => expect(useScheduleStore.getState().items.find((x) => x.id === "T2")?.plainDate).toBeUndefined());
    await waitFor(() => expect(screen.getByTestId("inspector-date")).toHaveValue(""));
    await waitFor(() => expect(screen.getByTestId("inbox-item-T2")).toBeInTheDocument());
    expect(useScheduleStore.getState().inboxOpen).toBe(true);
  });
  it("收件箱没有待确认区，壳不请求 proposals", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T1")).toBeInTheDocument());
    fireEvent.click(screen.getByTestId("schedule-inbox")); await waitFor(() => expect(screen.getByTestId("inbox-item-T3")).toBeInTheDocument());
    expect(screen.queryByTestId("pending-approve-O1")).not.toBeInTheDocument();
    expect(screen.queryByTestId("pending-reject-O1")).not.toBeInTheDocument();
    expect(screen.queryByText("待确认")).not.toBeInTheDocument();
    expect(calls.some((c) => c.url.includes("/api/schedule/proposals"))).toBe(false);
    const state = useScheduleStore.getState() as unknown as Record<string, unknown>;
    expect(state.pendingProposals).toBeUndefined(); expect(state.loadPending).toBeUndefined(); expect(state.decide).toBeUndefined();
  });
  it("proposal 的 SSE 事件只推进 revision，跳号才整表重载", async () => {
    render(<SchedulePane />); await waitFor(() => expect(screen.getByTestId("schedule-item-T1")).toBeInTheDocument());
    const before = useScheduleStore.getState(); expect(before.epoch).toBe("e1");
    const itemsBefore = before.items; const stateCalls = calls.filter((c) => c.url.endsWith("/api/schedule/state")).length;
    before.applyChanged({ type: "schedule/changed", epoch: "e1", revision: before.revision + 1, entity: "proposal", action: "updated", id: "P1", proposal: { id: "P1", state: "pending", operations: [] } });
    const after = useScheduleStore.getState();
    expect(after.revision).toBe(before.revision + 1); expect(after.items).toEqual(itemsBefore);
    expect(calls.filter((c) => c.url.endsWith("/api/schedule/state")).length).toBe(stateCalls);
    expect((after as unknown as Record<string, unknown>).pendingProposals).toBeUndefined();
    after.applyChanged({ type: "schedule/changed", epoch: "e1", revision: before.revision + 3, entity: "proposal", action: "updated", id: "P2", proposal: { id: "P2", state: "pending", operations: [] } });
    await waitFor(() => expect(calls.filter((c) => c.url.endsWith("/api/schedule/state")).length).toBeGreaterThan(stateCalls));
  });
});
