// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { loadRightRail, saveRightRail } from "../src/runtime/prefs";
import { inScheduleScope } from "../src/runtime/schedule";
import { useScheduleStore } from "../src/stores/schedule";
vi.mock("../src/runtime/schedule", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../src/runtime/schedule")>();
  return { ...actual, connectScheduleStream: (options: Parameters<typeof actual.connectScheduleStream>[0]) => actual.connectScheduleStream({ ...options, retryMs: () => 0 }) };
});
const stateResponse = (revision: number, title = "旧") => new Response(JSON.stringify({ today: "2026-12-21", rangeStart: "2026-12-21", rangeEnd: "2027-01-17", projects: [{ id: "personal", title: "个人" }, { id: "p1", title: "团队" }], items: [{ id: "T1", title, kind: "task", projectId: "personal", status: "planned", plainDate: "2026-12-22" }] }), { status: 200, headers: { "X-Schedule-Epoch": "e1", "X-Schedule-Revision": String(revision) } });
const sse = (events: Array<[string, unknown]>) => new Response(events.map(([event, data]) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`).join(""), { status: 200, headers: { "Content-Type": "text/event-stream" } });
const fetchMock = vi.fn();
beforeEach(() => { localStorage.clear(); fetchMock.mockReset(); vi.stubGlobal("fetch", fetchMock); useScheduleStore.setState({ open: false, epoch: null, revision: 0, projects: [], items: [], error: null, scope: "mine", view: "matrix", selectedId: null }); });
afterEach(() => { useScheduleStore.getState().disconnect(); vi.unstubAllGlobals(); });
describe("schedule store", () => {
  it("loadState 读 epoch/revision 头，三档过滤，409 不覆盖已有数据", async () => {
    fetchMock.mockResolvedValueOnce(stateResponse(5));
    await useScheduleStore.getState().loadState();
    expect(useScheduleStore.getState()).toMatchObject({ epoch: "e1", revision: 5, rangeStart: "2026-12-21", error: null });
    const item = useScheduleStore.getState().items[0];
    expect(inScheduleScope(item, "mine")).toBe(true); expect(inScheduleScope(item, "team")).toBe(false); expect(inScheduleScope(item, "all")).toBe(true);
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ error: "conflict", errorDetail: { code: "SCHEDULE_VERSION_CONFLICT", detail: "stale" } }), { status: 409 }));
    await useScheduleStore.getState().loadState();
    expect(useScheduleStore.getState().error).toContain("SCHEDULE_VERSION_CONFLICT"); expect(useScheduleStore.getState().items[0]?.title).toBe("旧");
  });
  it("SSE 断线后带 Last-Event-ID 重连并应用重放事件", async () => {
    const calls: Array<{ url: string; last: string | null }> = []; let eventCalls = 0;
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input); calls.push({ url, last: new Headers(init?.headers).get("Last-Event-ID") });
      if (url.endsWith("/api/schedule/state")) return Promise.resolve(stateResponse(1, "旧"));
      eventCalls += 1;
      if (eventCalls === 1) return Promise.resolve(sse([["schedule/ready", { type: "schedule/ready", epoch: "e1", revision: 1 }], ["schedule/changed", { type: "schedule/changed", epoch: "e1", revision: 2, entity: "item", action: "updated", item: { id: "T1", title: "第一次", version: 2 } }]]));
      const stream = new ReadableStream({ start(controller) { controller.enqueue(new TextEncoder().encode(`event: schedule/changed\ndata: ${JSON.stringify({ type: "schedule/changed", epoch: "e1", revision: 3, entity: "item", action: "updated", item: { id: "T1", title: "重放", version: 3 } })}\n\n`)); init?.signal?.addEventListener("abort", () => controller.close()); } });
      return Promise.resolve(new Response(stream, { status: 200, headers: { "Content-Type": "text/event-stream" } }));
    });
    await useScheduleStore.getState().connect();
    await vi.waitFor(() => expect(useScheduleStore.getState().revision).toBe(3));
    expect(useScheduleStore.getState().items[0]?.title).toBe("重放");
    const events = calls.filter((call) => call.url.endsWith("/api/schedule/events"));
    expect(events[0]?.last).toBe("e1:1"); expect(events[1]?.last).toBe("e1:2");
  });
  it("revision 跳号与 epoch 变化触发 state 重拉", async () => {
    useScheduleStore.setState({ epoch: "e1", revision: 2 });
    fetchMock.mockResolvedValueOnce(stateResponse(4, "重拉"));
    useScheduleStore.getState().applyChanged({ type: "schedule/changed", epoch: "e1", revision: 4, entity: "item", action: "updated", item: { id: "T1", title: "跳过" } });
    await vi.waitFor(() => expect(useScheduleStore.getState().items[0]?.title).toBe("重拉"));
    fetchMock.mockResolvedValueOnce(stateResponse(1, "新纪元"));
    useScheduleStore.getState().applyChanged({ type: "schedule/changed", epoch: "e2", revision: 1, entity: "item", action: "updated", item: { id: "T1", title: "旧纪元" } });
    await vi.waitFor(() => expect(useScheduleStore.getState().items[0]?.title).toBe("新纪元"));
    fetchMock.mockClear();
    useScheduleStore.getState().applyChanged({ type: "schedule/changed", epoch: "e1", revision: 1, entity: "item", action: "updated", item: { id: "T1", title: "重复" } });
    expect(fetchMock).not.toHaveBeenCalled(); expect(useScheduleStore.getState().items[0]?.title).toBe("新纪元");
  });
  it("right rail 旧 prefs 默认不变，schedule tab 可持久化", () => {
    localStorage.setItem("shell:rightRail:s1:1", JSON.stringify({ open: true, tab: "file" }));
    expect(loadRightRail("s1")).toEqual({ open: true, tab: "file" });
    saveRightRail("s1", { open: true, tab: "schedule" });
    expect(loadRightRail("s1")).toEqual({ open: true, tab: "schedule" });
  });
});
