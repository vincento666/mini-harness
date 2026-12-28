import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { deriveFileChanges, diffLines, fileChangesInRange, isFullRead, normalizePath, stripNumbering } from "../../src/core/files";

let seq = 0;
function record(type: string, payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

function call(callId: string, name: string, args: Record<string, unknown>): EventRecord {
  return record("tool/call", { step_id: "s1", tool_call_id: callId, name, arguments: args });
}

function result(callId: string, outcome: string, content = ""): EventRecord {
  return record("tool/result", { step_id: "s1", tool_call_id: callId, outcome, content });
}

function read(callId: string, path: string, content: string, offset?: number): EventRecord[] {
  return [
    call(callId, "read", offset === undefined ? { file_path: path } : { file_path: path, offset }),
    result(callId, "OK", content),
  ];
}

describe("files", () => {
  it("路径归一", () => {
    expect(normalizePath("./a/b.md")).toBe("a/b.md");
    expect(normalizePath("a//b.md")).toBe("a/b.md");
    expect(normalizePath("下面/a.md")).toBe("下面/a.md");
  });

  it("只有完整读取作基线", () => {
    expect(isFullRead({}, "1: a")).toBe(true);
    expect(isFullRead({ offset: 1 }, "1: a")).toBe(true);
    expect(isFullRead({ offset: 2 }, "2: a")).toBe(false);
    expect(isFullRead({}, "1: a\n\n(Output capped. Showing lines 1-1. Use offset=2 to continue.)")).toBe(false);
    expect(isFullRead({}, "1: a... (line truncated to 2000 chars)")).toBe(false);
    expect(stripNumbering("1: a\n2: b")).toBe("a\nb");
    expect(stripNumbering("")).toBe("");
  });

  it("write 基于 read 基线算 +3 −1", () => {
    seq = 0;
    const records = [
      ...read("r1", "a.txt", "1: a\n2: b\n3: c"),
      call("w1", "write", { file_path: "a.txt", content: "a\nb\nx\ny\nz" }),
      result("w1", "OK", "写了"),
    ];
    const changes = deriveFileChanges(records);
    expect(changes.order).toEqual(["a.txt"]);
    const diff = changes.byPath.get("a.txt")!;
    expect([diff.added, diff.removed]).toEqual([3, 1]);
    expect(changes.byCall.get("w1")).toMatchObject({ added: 3, removed: 1 });
  });

  it("无基线不伪造删除行", () => {
    seq = 0;
    const records = [
      call("w1", "write", { file_path: "new.txt", content: "x\ny" }),
      result("w1", "OK", ""),
    ];
    const diff = deriveFileChanges(records).byPath.get("new.txt")!;
    expect(diff.before).toBeNull();
    expect(diff.removed).toBe(0);
    expect(diff.added).toBe(2);
  });

  it("按交互区间汇总改过的文件：只算区间内的 write/edit，带聚合增删", () => {
    seq = 0;
    const records = [
      ...read("r1", "a.txt", "1: a\n2: b\n3: c"),
      call("w1", "write", { file_path: "a.txt", content: "a\nb\nx\ny\nz" }),
      result("w1", "OK", ""),
      call("w2", "write", { file_path: "b.md", content: "一\n二" }),
      result("w2", "OK", ""),
    ];
    // 第一次交互只到 w1 的结果（seq 2..3）。
    const first = fileChangesInRange(records, 2, 3);
    expect(first).toEqual([{ path: "a.txt", added: 3, removed: 1 }]);
    // 第二次交互只包含 w2。
    expect(fileChangesInRange(records, 4, 5)).toEqual([{ path: "b.md", added: 2, removed: 0 }]);
    // 覆盖整段时按首次变更顺序。
    expect(fileChangesInRange(records, 0, 5).map((item) => item.path)).toEqual(["a.txt", "b.md"]);
  });

  it("edit 的 before/after 与 replace_all", () => {
    seq = 0;
    const single = deriveFileChanges([
      ...read("r1", "a.txt", "1: foo\n2: bar"),
      call("e1", "edit", { file_path: "a.txt", old_string: "foo", new_string: "bar" }),
      result("e1", "OK", ""),
    ]);
    expect(single.byCall.get("e1")!.rows.filter((row) => row.type === "add").map((row) => row.text)).toEqual(["bar"]);
    expect(single.byPath.get("a.txt")!.added).toBe(1);
    expect(single.byPath.get("a.txt")!.removed).toBe(1);

    seq = 0;
    const all = deriveFileChanges([
      ...read("r1", "a.txt", "1: foo\n2: foo"),
      call("e1", "edit", { file_path: "a.txt", old_string: "foo", new_string: "bar", replace_all: true }),
      result("e1", "OK", ""),
    ]);
    expect(all.byPath.get("a.txt")!.after).toBe("bar\nbar");

    seq = 0;
    const ambiguous = deriveFileChanges([
      ...read("r1", "a.txt", "1: foo\n2: foo"),
      call("e1", "edit", { file_path: "a.txt", old_string: "foo", new_string: "bar", replace_all: false }),
      result("e1", "OK", ""),
    ]);
    expect(ambiguous.order).toEqual([]);
  });

  it("同一路径多次编辑与路径归一合并", () => {
    seq = 0;
    const records = [
      ...read("r1", "./a.txt", "1: a\n2: b\n3: c"),
      call("e1", "edit", { file_path: "a.txt", old_string: "b", new_string: "B" }),
      result("e1", "OK", ""),
      call("e2", "edit", { file_path: "./a.txt", old_string: "c", new_string: "C" }),
      result("e2", "OK", ""),
    ];
    const changes = deriveFileChanges(records);
    expect(changes.order).toEqual(["a.txt"]);
    expect(changes.byPath.get("a.txt")!.after).toBe("a\nB\nC");
    expect(changes.byPath.get("a.txt")!.before).toBe("a\nb\nc");
  });

  it("bash 不计入变更", () => {
    seq = 0;
    const changes = deriveFileChanges([
      call("b1", "bash", { command: "echo x > a.txt" }),
      result("b1", "OK", ""),
    ]);
    expect(changes.order).toEqual([]);
  });

  it("大文件截断仍可计算", () => {
    seq = 0;
    const large = Array.from({ length: 2500 }, (_, index) => `line-${index}`).join("\n");
    const records = [
      ...read("r1", "big.txt", ""),
      call("w1", "write", { file_path: "big.txt", content: large }),
      result("w1", "OK", ""),
    ];
    const diff = deriveFileChanges(records).byPath.get("big.txt")!;
    expect(diff.truncated).toBe(true);
    expect(diff.added).toBe(2000);
  });

  it("无基线行级 diff 只看新增", () => {
    const result = diffLines(null, "a\nb");
    expect(result.removed).toBe(0);
    expect(result.rows.map((row) => row.type)).toEqual(["add", "add"]);
  });
});
