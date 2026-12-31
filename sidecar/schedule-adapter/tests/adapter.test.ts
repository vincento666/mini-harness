import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, it } from "vitest";

import { createAdapter } from "../src/adapter.js";
import {
  commitWrite,
  ensureWorkspaceDirectories,
  writeJsonAtomic,
} from "../vendor/core/src/index.js";

export async function serve(): Promise<{ url: string; close: () => Promise<void> }> {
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
    close: () => new Promise<void>((done) => server.close(() => done())),
  };
}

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
