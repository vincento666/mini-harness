import { chmod, mkdtemp, readdir, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";

import { createAdapter } from "../src/adapter.js";
import {
  commitWrite,
  ensureWorkspaceDirectories,
  writeJsonAtomic,
} from "../vendor/core/src/index.js";

export async function serve(): Promise<{ url: string; root: string; close: () => Promise<void> }> {
  const root = await mkdtemp(join(tmpdir(), "schedule-adapter-http-"));
  const timestamp = new Date().toISOString();
  await ensureWorkspaceDirectories(root);
  await writeJsonAtomic(join(root, "workspace.json"), {
    schemaVersion: 1,
    id: "default",
    name: "w",
    defaultTimeZone: "UTC",
    weekStart: "monday",
    aiWritePolicy: "manual_each",
    version: 1,
    createdAt: timestamp,
    updatedAt: timestamp,
  });
  await commitWrite(root, "put_item", [
    { id: "i1", projectId: "p1", title: "I1", kind: "task", plainDate: "2026-01-01" },
  ]);
  const server = createAdapter(root);
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  const { port } = server.address() as { port: number };
  return {
    url: `http://127.0.0.1:${port}`,
    root,
    close: () => new Promise<void>((done) => server.close(() => done())),
  };
}

const json = { "content-type": "application/json" };

it("只读面：state / items/{id} / export 带 epoch/revision 头", async () => {
  const { url, close } = await serve();
  try {
    const state = await fetch(`${url}/schedule/state`);
    expect(state.headers.get("x-schedule-epoch")).toBeTruthy();
    expect(state.headers.get("x-schedule-revision")).toBe("0");
    expect(await state.json()).toMatchObject({
      today: expect.any(String),
      rangeStart: expect.any(String),
      rangeEnd: expect.any(String),
      items: [{ id: "i1" }],
      activeTimer: null,
    });
    expect((await fetch(`${url}/schedule/items/i1`)).status).toBe(200);
    expect(await (await fetch(`${url}/schedule/export`)).json()).toMatchObject({ items: [{ id: "i1" }] });
  } finally {
    await close();
  }
});

it("items/{id} 不存在回 404 SCHEDULE_ITEM_NOT_FOUND，错误信封双形状", async () => {
  const { url, close } = await serve();
  try {
    const response = await fetch(`${url}/schedule/items/nope`);
    expect(response.status).toBe(404);
    expect(await response.json()).toMatchObject({
      error: "item not found",
      errorDetail: {
        code: "SCHEDULE_ITEM_NOT_FOUND",
        detail: "item not found",
        retryable: false,
        field: null,
        details: null,
        epoch: expect.any(String),
        revision: 0,
      },
    });
  } finally {
    await close();
  }
});

it("canonical /api/* 与兼容 /schedule/* 命中同一实现：同响应体、同 revision、同一份数据", async () => {
  const { url, close } = await serve();
  try {
    const viaApi = await fetch(`${url}/api/state`);
    const viaSchedule = await fetch(`${url}/schedule/state`);
    expect(viaApi.status).toBe(200);
    expect(viaSchedule.status).toBe(200);
    expect(viaApi.headers.get("x-schedule-epoch")).toBe(viaSchedule.headers.get("x-schedule-epoch"));
    expect(viaApi.headers.get("x-schedule-revision")).toBe(viaSchedule.headers.get("x-schedule-revision"));
    expect(await viaApi.json()).toEqual(await viaSchedule.json());
    // 写面两条前缀同源：经 /api 建的条目，经 /schedule 读得到；反过来也一样。
    const created = await fetch(`${url}/api/items`, {
      method: "POST",
      headers: json,
      body: JSON.stringify({ id: "dual1", projectId: "p1", title: "D", kind: "task" }),
    });
    expect(created.status).toBe(201);
    const readBack = await fetch(`${url}/schedule/items/dual1`);
    expect(readBack.status).toBe(200);
    expect(((await readBack.json()) as { item: { id: string } }).item.id).toBe("dual1");
    const updated = await fetch(`${url}/schedule/items/dual1`, {
      method: "PUT",
      headers: json,
      body: JSON.stringify({ title: "D2" }),
    });
    expect(updated.status).toBe(200);
    const viaApiAgain = await fetch(`${url}/api/items/dual1`);
    expect(((await viaApiAgain.json()) as { item: { title: string } }).item.title).toBe("D2");
    // SSE 两条前缀都开（读一帧就断开，避免挂住 close）。
    for (const prefix of ["/api/events", "/schedule/events"]) {
      const reader = (await fetch(`${url}${prefix}`)).body!.getReader();
      await reader.read();
      await reader.cancel();
    }
    // 两前缀都不得把契约面外端点放出来。
    for (const path of ["/api/proposals", "/schedule/proposals", "/api/clear-workspace", "/schedule/clear-workspace"]) {
      expect((await fetch(`${url}${path}`)).status).toBe(404);
    }
  } finally {
    await close();
  }
});

it("契约面外端点 404", async () => {
  const { url, close } = await serve();
  try {
    for (const path of ["/schedule/proposals", "/schedule/clear-workspace", "/schedule/seed-fixtures"]) {
      expect((await fetch(`${url}${path}`)).status).toBe(404);
    }
  } finally {
    await close();
  }
});

it("items 写面：POST/PUT/DELETE 推进 revision；LWW 忽略 expectedVersion；actor 头不改变语义", async () => {
  const { url, root, close } = await serve();
  try {
    const created = await fetch(`${url}/schedule/items`, {
      method: "POST",
      headers: { ...json, "x-schedule-actor": "ai" },
      body: JSON.stringify({ projectId: "p1", title: "N", kind: "task", plainDate: "2026-02-02", refTaskId: "t-1" }),
    });
    expect(created.status).toBe(201);
    expect(created.headers.get("x-schedule-revision")).toBe("1");
    const { item } = (await created.json()) as { item: { id: string; refTaskId: string } };
    expect(item.refTaskId).toBe("t-1");
    expect(await readdir(join(root, "proposals"))).toEqual([]);
    const updated = await fetch(`${url}/schedule/items/${item.id}`, {
      method: "PUT",
      headers: json,
      body: JSON.stringify({ title: "N2", expectedVersion: 999 }),
    });
    expect(updated.status).toBe(200);
    expect(updated.headers.get("x-schedule-revision")).toBe("2");
    expect(((await updated.json()) as { item: { title: string } }).item.title).toBe("N2");
    const deleted = await fetch(`${url}/schedule/items/${item.id}`, { method: "DELETE" });
    expect(deleted.status).toBe(204);
    expect(deleted.headers.get("x-schedule-revision")).toBe("3");
    expect((await fetch(`${url}/schedule/items/${item.id}`)).status).toBe(404);
  } finally {
    await close();
  }
});

it("A-8：落收件箱＝省略/清除 plainDate，不落＝带 plainDate 直写", async () => {
  const { url, close } = await serve();
  try {
    const inbox = await fetch(`${url}/schedule/items`, {
      method: "POST",
      headers: json,
      body: JSON.stringify({ projectId: "p1", title: "I", kind: "task", plainDate: "2026-03-03", inbox: true }),
    });
    const inboxItem = ((await inbox.json()) as { item: { id: string; plainDate?: string } }).item;
    expect(inboxItem.plainDate).toBeUndefined();
    const dated = await fetch(`${url}/schedule/items`, {
      method: "POST",
      headers: json,
      body: JSON.stringify({ projectId: "p1", title: "D", kind: "task", plainDate: "2026-03-04" }),
    });
    const datedItem = ((await dated.json()) as { item: { id: string; plainDate?: string } }).item;
    expect(datedItem.plainDate).toBe("2026-03-04");
    const moved = await fetch(`${url}/schedule/items/${datedItem.id}`, {
      method: "PUT",
      headers: json,
      body: JSON.stringify({ inbox: true }),
    });
    expect(((await moved.json()) as { item: { plainDate?: string } }).item.plainDate).toBeUndefined();
  } finally {
    await close();
  }
});

it("projects / stages / workspace / timer / import 写面；aiWritePolicy 不可改写", async () => {
  const { url, close } = await serve();
  try {
    expect((await fetch(`${url}/schedule/projects`, { method: "POST", headers: json, body: JSON.stringify({ id: "p2", title: "P2" }) })).status).toBe(201);
    expect((await fetch(`${url}/schedule/projects/p2`, { method: "PUT", headers: json, body: JSON.stringify({ title: "P2b" }) })).status).toBe(200);
    expect((await fetch(`${url}/schedule/stages`, { method: "POST", headers: json, body: JSON.stringify({ id: "s1", title: "S1", colorToken: "blue" }) })).status).toBe(201);
    expect((await fetch(`${url}/schedule/stages/s1`, { method: "PUT", headers: json, body: JSON.stringify({ title: "S1b" }) })).status).toBe(200);
    expect((await fetch(`${url}/schedule/stages/s1`, { method: "DELETE" })).status).toBe(204);
    const workspace = await fetch(`${url}/schedule/workspace`, {
      method: "PATCH",
      headers: json,
      body: JSON.stringify({ dailyCapacityMinutes: 300, aiWritePolicy: "auto_apply" }),
    });
    expect(workspace.status).toBe(200);
    expect(((await workspace.json()) as { workspace: unknown }).workspace).toMatchObject({
      aiWritePolicy: "manual_each",
      dailyCapacityMinutes: 300,
    });
    expect((await fetch(`${url}/schedule/timer/start`, { method: "POST", headers: json, body: JSON.stringify({ itemId: "i1", mode: "countup" }) })).status).toBe(200);
    expect((await fetch(`${url}/schedule/timer/stop`, { method: "POST" })).status).toBe(200);
    const exported = await (await fetch(`${url}/schedule/export`)).json();
    expect((await fetch(`${url}/schedule/import`, { method: "POST", headers: json, body: JSON.stringify(exported) })).status).toBe(200);
  } finally {
    await close();
  }
});

it("SSE：ready / changed / Last-Event-ID 重放 / 跳号与换 epoch 触发 resync", async () => {
  const { url, close } = await serve();
  try {
    const epoch = (await fetch(`${url}/schedule/state`)).headers.get("x-schedule-epoch") as string;
    const open = async (headers?: Record<string, string>): Promise<string> => {
      const reader = (await fetch(`${url}/schedule/events`, headers ? { headers } : undefined)).body!.getReader();
      const chunk = await reader.read();
      await reader.cancel();
      return new TextDecoder().decode(chunk.value);
    };
    expect(await open()).toContain("event: schedule/ready");
    await fetch(`${url}/schedule/items`, { method: "POST", headers: json, body: JSON.stringify({ projectId: "p1", title: "S", kind: "task" }) });
    const replay = await open({ "last-event-id": `${epoch}:0` });
    expect(replay).toContain("event: schedule/changed");
    expect(replay).toContain('"requiresResync":false');
    expect(await open({ "last-event-id": `${epoch}:99` })).toContain("event: schedule/resync");
    expect(await open({ "last-event-id": "other-epoch:0" })).toContain("event: schedule/resync");
  } finally {
    await close();
  }
});

it("undo / redo：各自 revision +1 并发事件；空栈回 409 且不推进 revision", async () => {
  const { url, close } = await serve();
  try {
    await fetch(`${url}/schedule/items`, { method: "POST", headers: json, body: JSON.stringify({ projectId: "p1", title: "U", kind: "task" }) });
    const undone = await fetch(`${url}/schedule/undo`, { method: "POST" });
    expect(undone.status).toBe(200);
    expect(undone.headers.get("x-schedule-revision")).toBe("2");
    const redone = await fetch(`${url}/schedule/redo`, { method: "POST" });
    expect(redone.headers.get("x-schedule-revision")).toBe("3");
    const empty = await fetch(`${url}/schedule/redo`, { method: "POST" });
    expect(empty.status).toBe(409);
    expect(empty.headers.get("x-schedule-revision")).toBe("3");
    expect(await empty.json()).toMatchObject({ errorDetail: { code: "SCHEDULE_NOTHING_TO_REDO" } });
  } finally {
    await close();
  }
});

it("PATCH workspace：先全量校验再写，被拒的 PATCH 不动工作区且不推进 revision", async () => {
  const { url, root, close } = await serve();
  try {
    const rejected = await fetch(`${url}/schedule/workspace`, {
      method: "PATCH",
      headers: json,
      body: JSON.stringify({ dailyCapacityMinutes: 300, weekStart: "funday" }),
    });
    expect(rejected.status).toBe(400);
    expect(await rejected.json()).toMatchObject({ errorDetail: { code: "SCHEDULE_INVALID_INPUT" } });
    expect(rejected.headers.get("x-schedule-revision")).toBe("0");
    const untouched = (await (await fetch(`${url}/schedule/state`)).json()) as {
      workspace: { dailyCapacityMinutes?: number; weekStart: string; members?: unknown[] };
    };
    expect(untouched.workspace.dailyCapacityMinutes).toBeUndefined();
    expect(untouched.workspace.weekStart).toBe("monday");
    const journal = JSON.parse(await readFile(join(root, "undo", "journal.json"), "utf8")) as {
      undo: { op: string }[];
    };
    expect(journal.undo.map((record) => record.op)).not.toContain("set_daily_capacity_minutes");

    const both = await fetch(`${url}/schedule/workspace`, {
      method: "PATCH",
      headers: json,
      body: JSON.stringify({ dailyCapacityMinutes: 240, weekStart: "sunday" }),
    });
    expect(both.status).toBe(200);
    expect(both.headers.get("x-schedule-revision")).toBe("2");
    expect(((await both.json()) as { workspace: unknown }).workspace).toMatchObject({
      dailyCapacityMinutes: 240,
      weekStart: "sunday",
    });

    const badTeam = await fetch(`${url}/schedule/workspace`, {
      method: "PATCH",
      headers: json,
      body: JSON.stringify({ enableTeam: false }),
    });
    expect(badTeam.status).toBe(400);
    expect(badTeam.headers.get("x-schedule-revision")).toBe("2");
    const afterTeam = (await (await fetch(`${url}/schedule/state`)).json()) as {
      workspace: { members?: unknown[] };
    };
    expect(afterTeam.workspace.members).toBeUndefined();
  } finally {
    await close();
  }
});

it("并发 POST：6 条各留一条 undo 记录，undo 一次只撤一条", async () => {
  const { url, root, close } = await serve();
  try {
    const ids = ["c1", "c2", "c3", "c4", "c5", "c6"];
    const responses = await Promise.all(
      ids.map((id) =>
        fetch(`${url}/schedule/items`, {
          method: "POST",
          headers: json,
          body: JSON.stringify({ id, projectId: "p1", title: id, kind: "task" }),
        }),
      ),
    );
    expect(responses.map((response) => response.status)).toEqual(ids.map(() => 201));
    const undone = await fetch(`${url}/schedule/undo`, { method: "POST" });
    expect(undone.status).toBe(200);
    const undoneIds = ((await undone.json()) as { ids: string[] }).ids;
    expect(undoneIds).toHaveLength(1);
    expect(ids).toContain(undoneIds[0]);
    expect((await readdir(join(root, "items"))).filter((name) => name.startsWith("c"))).toHaveLength(5);
  } finally {
    await close();
  }
});

it("PUT items：路径 id 永远胜出，body.id 不新建条目", async () => {
  const { url, root, close } = await serve();
  try {
    const response = await fetch(`${url}/schedule/items/i1`, {
      method: "PUT",
      headers: json,
      body: JSON.stringify({ id: "other", title: "T" }),
    });
    expect(response.status).toBe(200);
    expect(((await response.json()) as { item: { id: string; title: string } }).item).toMatchObject({
      id: "i1",
      title: "T",
    });
    expect((await fetch(`${url}/schedule/items/other`)).status).toBe(404);
    expect(await readdir(join(root, "items"))).not.toContain("other.json");
  } finally {
    await close();
  }
});

it("A-8：跨日条目落收件箱清除整段日期（plainDate / endsDate / startsAt / endsAt）", async () => {
  const { url, close } = await serve();
  try {
    const created = await fetch(`${url}/schedule/items`, {
      method: "POST",
      headers: json,
      body: JSON.stringify({
        projectId: "p1",
        title: "Span",
        kind: "task",
        plainDate: "2026-03-03",
        endsDate: "2026-03-05",
        startsAt: "09:00",
        endsAt: "10:00",
      }),
    });
    expect(created.status).toBe(201);
    const { item } = (await created.json()) as { item: { id: string; plainDate?: string; endsDate?: string } };
    expect(item).toMatchObject({ plainDate: "2026-03-03", endsDate: "2026-03-05" });
    const moved = await fetch(`${url}/schedule/items/${item.id}`, {
      method: "PUT",
      headers: json,
      body: JSON.stringify({ inbox: true }),
    });
    expect(moved.status).toBe(200);
    const movedItem = ((await moved.json()) as { item: Record<string, unknown> }).item;
    for (const key of ["plainDate", "endsDate", "startsAt", "endsAt"]) {
      expect(movedItem).not.toHaveProperty(key);
    }
  } finally {
    await close();
  }
});

it("undo 中途失败回 409 SCHEDULE_UNDO_FAILED 且 retryable=false", async () => {
  const { url, root, close } = await serve();
  try {
    await fetch(`${url}/schedule/items`, {
      method: "POST",
      headers: json,
      body: JSON.stringify({ projectId: "p1", title: "U", kind: "task" }),
    });
    await chmod(join(root, "items"), 0o500);
    const failed = await fetch(`${url}/schedule/undo`, { method: "POST" });
    expect(failed.status).toBe(409);
    expect(await failed.json()).toMatchObject({
      errorDetail: { code: "SCHEDULE_UNDO_FAILED", retryable: false },
    });
  } finally {
    await chmod(join(root, "items"), 0o755);
    await close();
  }
});
