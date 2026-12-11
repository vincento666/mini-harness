import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { memoryInjections } from "../../src/core/memory";

function record(seq: number, payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type: "memory/loaded", session_id: "s", seq, ts: "2026-12-10T00:00:00Z", payload };
}

describe("memoryInjections", () => {
  it("零注入时返回空列表（徽标隐藏）", () => {
    expect(memoryInjections([])).toEqual([]);
  });

  it("每个 scope 只取最新一条，压缩后重发替换旧记录不累加", () => {
    const views = memoryInjections([
      record(1, { scope: "project", kind: "index", path: "/w/.memory/MEMORY.md", content: "(topics/a.md) (topics/b.md)" }),
      record(2, { scope: "project", kind: "index", path: "/w/.memory/MEMORY.md", content: "(topics/c.md)" }),
    ]);
    expect(views).toHaveLength(1);
    expect(views[0]).toMatchObject({ scope: "project", kind: "index", topics: ["topics/c.md"] });
  });

  it("同一 topic 链接重复出现只计一次", () => {
    const views = memoryInjections([
      record(1, { scope: "project", kind: "index", path: "MEMORY.md", content: "(topics/a.md)\n(topics/a.md)\n(topics/b.md)" }),
    ]);
    expect(views[0].topics).toEqual(["topics/a.md", "topics/b.md"]);
  });

  it("removed: true 移除该 scope", () => {
    expect(
      memoryInjections([
        record(1, { scope: "user", kind: "index", content: "(topics/a.md)" }),
        record(2, { scope: "user", removed: true }),
      ]),
    ).toEqual([]);
  });

  it("多 scope 同时列出，各自按最新 content 计数", () => {
    const views = memoryInjections([
      record(1, { scope: "project", kind: "index", content: "(topics/a.md) (topics/b.md)" }),
      record(2, { scope: "user", kind: "index", content: "(topics/u.md)" }),
    ]);
    expect(views.map((view) => [view.scope, view.topics.length])).toEqual([
      ["project", 2],
      ["user", 1],
    ]);
  });

  it("非索引模式不提取 topic，只保留文件名路径", () => {
    const views = memoryInjections([
      record(1, { scope: "project", kind: "file", path: "/w/.memory/MEMORY.md", content: "(topics/a.md)" }),
    ]);
    expect(views[0]).toMatchObject({ scope: "project", kind: "file", path: "/w/.memory/MEMORY.md", topics: [] });
  });

  it("truncated 标记透出", () => {
    expect(memoryInjections([record(1, { scope: "project", kind: "file", path: "MEMORY.md", truncated: true })])[0].truncated).toBe(true);
  });

  it("坏 payload 降级：content 非字符串只显示 scope，缺 scope 则跳过", () => {
    const views = memoryInjections([
      record(1, { scope: "project", kind: "index", content: 42 }),
      record(2, { kind: "index", content: "(topics/a.md)" }),
    ]);
    expect(views).toHaveLength(1);
    expect(views[0]).toMatchObject({ scope: "project", topics: [], path: null, kind: "index" });
  });
});
