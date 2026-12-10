import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { deriveFences, FENCE_TEXT } from "../../src/core/fences";

let seq = 0;
function record(type: string, payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

describe("fences", () => {
  it("七条码到文案逐字固定", () => {
    expect(FENCE_TEXT).toEqual({
      OUTSIDE_WORKSPACE: "只能读写会话工作区内的路径",
      SANDBOX_DENIES_WRITE: "当前只读档位不允许写",
      SANDBOX_UNAVAILABLE: "没有可用的受限执行器",
      APPROVAL_DENIED: "人拒绝了这次操作",
      APPROVAL_UNAVAILABLE: "问不到人，按拒绝处理",
      WRITE_WITHOUT_READ: "先 read 再 write/edit",
      STALE_EDIT: "文件已变，先重新 read",
    });
  });

  it("error/fence 缺失 path 时回落 raw_path", () => {
    seq = 0;
    const rows = deriveFences([
      record("error/fence", { code: "OUTSIDE_WORKSPACE", raw_path: "../x", detail: "越界" }),
    ]);
    expect(rows[0]).toMatchObject({
      code: "OUTSIDE_WORKSPACE",
      path: "../x",
      text: "只能读写会话工作区内的路径",
    });
  });

  it("tool/result 的两条 outcome 也生成教学卡", () => {
    seq = 0;
    const rows = deriveFences([
      record("tool/call", { tool_call_id: "c1", name: "write", arguments: { file_path: "a.txt" } }),
      record("tool/result", { tool_call_id: "c1", outcome: "WRITE_WITHOUT_READ", content: "先读" }),
      record("tool/call", { tool_call_id: "c2", name: "edit", arguments: { file_path: "b.txt" } }),
      record("tool/result", { tool_call_id: "c2", outcome: "STALE_EDIT", content: "重读" }),
      record("tool/result", { tool_call_id: "c3", outcome: "OK", content: "" }),
    ]);
    expect(rows.map((row) => [row.code, row.path, row.text])).toEqual([
      ["WRITE_WITHOUT_READ", "a.txt", "先 read 再 write/edit"],
      ["STALE_EDIT", "b.txt", "文件已变，先重新 read"],
    ]);
  });
});
