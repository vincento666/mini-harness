// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../src/runtime/http";
import {
  changeStageWipLimit,
  createProject,
  createStage,
  deleteProject,
  deleteScheduleItem,
  deleteStage,
  exportScheduleWorkspace,
  importScheduleWorkspace,
  moveStage,
  patchScheduleWorkspace,
  recolorStage,
  renameProject,
  renameStage,
} from "../../src/runtime/schedule";

const fetchMock = vi.fn();
const json = (body: unknown, status: number, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers });
const meta = (revision: number) => ({ "X-Schedule-Epoch": "e1", "X-Schedule-Revision": String(revision) });
const lastCall = () => {
  const [url, init] = fetchMock.mock.calls.at(-1) as [string, RequestInit];
  return { url, method: init?.method, body: init?.body, init };
};
const errorBody = (code: string, detail: string) => ({ error: detail, errorDetail: { code, detail } });

beforeEach(() => {
  localStorage.clear();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("schedule client · deleteScheduleItem", () => {
  it("DELETE /api/schedule/items/{id}；204 无正文 → deleted=true", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204, headers: meta(7) }));
    const result = await deleteScheduleItem("T 1/a");
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/items/T%201%2Fa");
    expect(call.method).toBe("DELETE");
    expect(call.body).toBeUndefined();
    expect(result).toEqual({ deleted: true, id: "T 1/a", epoch: "e1", revision: 7 });
  });

  it("404 走错误信封，抛 ApiError 且带 code", async () => {
    fetchMock.mockResolvedValueOnce(json(errorBody("SCHEDULE_ITEM_NOT_FOUND", "item not found"), 404));
    await expect(deleteScheduleItem("gone")).rejects.toMatchObject({ status: 404, code: "SCHEDULE_ITEM_NOT_FOUND" });
  });
});

describe("schedule client · projects CRUD", () => {
  it("createProject POST /api/schedule/projects，201 回 {project}", async () => {
    fetchMock.mockResolvedValueOnce(json({ project: { id: "p1", title: "工作", colorToken: "blue", version: 1 } }, 201, meta(1)));
    const result = await createProject({ title: "工作", colorToken: "blue" });
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/projects");
    expect(call.method).toBe("POST");
    expect(JSON.parse(String(call.body))).toEqual({ title: "工作", colorToken: "blue" });
    expect(result.project).toMatchObject({ id: "p1", title: "工作", colorToken: "blue" });
    expect(result.revision).toBe(1);
  });

  it("createProject 支持显式 id（undo 恢复原记录）", async () => {
    fetchMock.mockResolvedValueOnce(json({ project: { id: "p0", title: "旧", colorToken: "teal", version: 1 } }, 201, meta(1)));
    await createProject({ id: "p0", title: "旧", colorToken: "teal" });
    expect(JSON.parse(String(lastCall().body))).toEqual({ id: "p0", title: "旧", colorToken: "teal" });
  });

  it("409 重名（冻结源返回 {error} 字符串信封）→ ApiError HTTP_ERROR", async () => {
    fetchMock.mockResolvedValueOnce(json({ error: 'A project named "工作" already exists' }, 409));
    await expect(createProject({ title: "工作" })).rejects.toMatchObject({ status: 409, code: "HTTP_ERROR" });
  });

  it("renameProject PUT /api/schedule/projects/{id}，200 回 {project}", async () => {
    fetchMock.mockResolvedValueOnce(json({ project: { id: "p1", title: "新名", version: 2 } }, 200, meta(2)));
    const result = await renameProject("p1", "新名");
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/projects/p1");
    expect(call.method).toBe("PUT");
    expect(JSON.parse(String(call.body))).toEqual({ title: "新名" });
    expect(result.project.version).toBe(2);
  });

  it("deleteProject DELETE /api/schedule/projects/{id}；204 无正文 → deleted=true", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204, headers: meta(3) }));
    const result = await deleteProject("p1");
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/projects/p1");
    expect(call.method).toBe("DELETE");
    expect(result).toEqual({ deleted: true, id: "p1", epoch: "e1", revision: 3 });
  });

  it("deleteProject 404 抛 ApiError", async () => {
    fetchMock.mockResolvedValueOnce(json(errorBody("SCHEDULE_NOT_FOUND", "project not found"), 404));
    await expect(deleteProject("p404")).rejects.toBeInstanceOf(ApiError);
  });
});

describe("schedule client · stages CRUD", () => {
  it("createStage POST /api/schedule/stages，201 回 {stage}", async () => {
    fetchMock.mockResolvedValueOnce(json({ stage: { id: "todo", title: "待办", colorToken: "blue" } }, 201, meta(1)));
    const result = await createStage({ title: "待办", colorToken: "blue" });
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/stages");
    expect(call.method).toBe("POST");
    expect(JSON.parse(String(call.body))).toEqual({ title: "待办", colorToken: "blue" });
    expect(result.stage.id).toBe("todo");
  });

  it("createStage 透传可选 id 与 wipLimit", async () => {
    fetchMock.mockResolvedValueOnce(json({ stage: { id: "s1", title: "评审", colorToken: "purple", wipLimit: 3 } }, 201, meta(1)));
    const result = await createStage({ id: "s1", title: "评审", colorToken: "purple", wipLimit: 3 });
    expect(JSON.parse(String(lastCall().body))).toEqual({ id: "s1", title: "评审", colorToken: "purple", wipLimit: 3 });
    expect(result.stage.wipLimit).toBe(3);
  });

  it("renameStage PUT /api/schedule/stages/{id}，body {title}（同一路由四种操作之一）", async () => {
    fetchMock.mockResolvedValueOnce(json({ stage: { id: "s1", title: "新名" } }, 200, meta(2)));
    const result = await renameStage("s 1", "新名");
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/stages/s%201");
    expect(call.method).toBe("PUT");
    expect(JSON.parse(String(call.body))).toEqual({ title: "新名" });
    expect(result.stage.title).toBe("新名");
  });

  it("recolorStage PUT {colorToken}", async () => {
    fetchMock.mockResolvedValueOnce(json({ stage: { id: "s1", colorToken: "red" } }, 200, meta(2)));
    const result = await recolorStage("s1", "red");
    expect(JSON.parse(String(lastCall().body))).toEqual({ colorToken: "red" });
    expect(result.stage.colorToken).toBe("red");
  });

  it("moveStage PUT {direction}；回 {stages} 而非 {stage}", async () => {
    fetchMock.mockResolvedValueOnce(json({ stages: [{ id: "todo" }, { id: "doing" }] }, 200, meta(4)));
    const result = await moveStage("doing", "up");
    const call = lastCall();
    expect(call.method).toBe("PUT");
    expect(JSON.parse(String(call.body))).toEqual({ direction: "up" });
    expect(result).toEqual({ stages: [{ id: "todo" }, { id: "doing" }], epoch: "e1", revision: 4 });
  });

  it("changeStageWipLimit PUT {wipLimit}；null 表示清除上限", async () => {
    fetchMock.mockResolvedValueOnce(json({ stage: { id: "s1", wipLimit: 2 } }, 200, meta(5)));
    const set = await changeStageWipLimit("s1", 2);
    expect(JSON.parse(String(lastCall().body))).toEqual({ wipLimit: 2 });
    expect(set.stage.wipLimit).toBe(2);

    fetchMock.mockResolvedValueOnce(json({ stage: { id: "s1" } }, 200, meta(6)));
    const cleared = await changeStageWipLimit("s1", null);
    expect(JSON.parse(String(lastCall().body))).toEqual({ wipLimit: null });
    expect(cleared.stage.wipLimit).toBeUndefined();
  });

  it("deleteStage DELETE /api/schedule/stages/{id}；204 → deleted=true", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204, headers: meta(7) }));
    const result = await deleteStage("s1");
    expect(lastCall()).toMatchObject({ url: "/api/schedule/stages/s1", method: "DELETE" });
    expect(result).toEqual({ deleted: true, id: "s1", epoch: "e1", revision: 7 });
  });

  it("stage 400/404 抛 ApiError", async () => {
    fetchMock.mockResolvedValueOnce(json(errorBody("SCHEDULE_NOT_FOUND", "stage not found"), 404));
    await expect(renameStage("s404", "x")).rejects.toMatchObject({ status: 404, code: "SCHEDULE_NOT_FOUND" });
  });
});

describe("schedule client · patchWorkspace", () => {
  it("PATCH /api/schedule/workspace，200 回 {workspace}", async () => {
    fetchMock.mockResolvedValueOnce(json({ workspace: { id: "ws", dailyCapacityMinutes: 300, version: 4 } }, 200, meta(4)));
    const result = await patchScheduleWorkspace({ dailyCapacityMinutes: 300 });
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/workspace");
    expect(call.method).toBe("PATCH");
    expect(JSON.parse(String(call.body))).toEqual({ dailyCapacityMinutes: 300 });
    expect(result.workspace).toMatchObject({ dailyCapacityMinutes: 300, version: 4 });
    expect(result.revision).toBe(4);
  });

  it("weekStart / enableTeam + memberName 透传", async () => {
    fetchMock.mockResolvedValueOnce(json({ workspace: { id: "ws", weekStart: "sunday" } }, 200, meta(1)));
    await patchScheduleWorkspace({ weekStart: "sunday" });
    expect(JSON.parse(String(lastCall().body))).toEqual({ weekStart: "sunday" });

    fetchMock.mockResolvedValueOnce(json({ workspace: { id: "ws", members: [{ id: "m", name: "阿明" }] } }, 200, meta(2)));
    await patchScheduleWorkspace({ enableTeam: true, memberName: "阿明" });
    expect(JSON.parse(String(lastCall().body))).toEqual({ enableTeam: true, memberName: "阿明" });
  });

  it("400（空 patch / 非法值）抛 ApiError", async () => {
    fetchMock.mockResolvedValueOnce(json(errorBody("SCHEDULE_INVALID_INPUT", "dailyCapacityMinutes, weekStart or enableTeam is required"), 400));
    await expect(patchScheduleWorkspace({})).rejects.toMatchObject({ status: 400, code: "SCHEDULE_INVALID_INPUT" });
  });
});

describe("schedule client · export / import", () => {
  const exported = {
    workspace: { id: "ws", name: "工作区", version: 2 },
    projects: [{ id: "p1", title: "工作" }],
    items: [{ id: "T1", title: "写方案", kind: "task" as const, projectId: "p1", status: "planned" as const }],
  };

  it("GET /api/schedule/export 回 {workspace,projects,items} + meta", async () => {
    fetchMock.mockResolvedValueOnce(json(exported, 200, meta(9)));
    const result = await exportScheduleWorkspace();
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/export");
    expect(call.method ?? "GET").toBe("GET");
    expect(result).toEqual({ ...exported, epoch: "e1", revision: 9 });
  });

  it("POST /api/schedule/import，200 回 {ok, backupDir}", async () => {
    fetchMock.mockResolvedValueOnce(json({ ok: true, backupDir: "/w/backups/2027-01-01T00-00-00-000Z" }, 200, meta(10)));
    const result = await importScheduleWorkspace(exported);
    const call = lastCall();
    expect(call.url).toBe("/api/schedule/import");
    expect(call.method).toBe("POST");
    expect(JSON.parse(String(call.body))).toEqual(exported);
    expect(result).toEqual({ ok: true, backupDir: "/w/backups/2027-01-01T00-00-00-000Z", epoch: "e1", revision: 10 });
  });

  it("import 400 非法包抛 ApiError", async () => {
    fetchMock.mockResolvedValueOnce(json(errorBody("SCHEDULE_INVALID_INPUT", "Invalid workspace file: bad payload"), 400));
    await expect(importScheduleWorkspace({ workspace: {}, projects: [], items: [] })).rejects.toMatchObject({ status: 400, code: "SCHEDULE_INVALID_INPUT" });
  });
});

describe("schedule client · 既有导出未受扰动", () => {
  it("现有 createScheduleItem / fetchScheduleState 路径不变", async () => {
    fetchMock.mockResolvedValueOnce(json({ item: { id: "T1" } }, 201, meta(1)));
    await (await import("../../src/runtime/schedule")).createScheduleItem({ title: "x", kind: "task", projectId: "p1" });
    expect(lastCall().url).toBe("/api/schedule/items");
    expect(lastCall().method).toBe("POST");

    fetchMock.mockResolvedValueOnce(json({ today: "2027-01-01", rangeStart: "2026-12-28", rangeEnd: "2027-01-24", projects: [], items: [] }, 200, meta(1)));
    await (await import("../../src/runtime/schedule")).fetchScheduleState();
    expect(lastCall().url).toBe("/api/schedule/state");
  });
});
