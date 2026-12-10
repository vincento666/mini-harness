import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { trajectory } from "../../src/core/trajectory";

let seq = 0;
function record(
  type: string,
  payload: Record<string, unknown> = {},
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts, payload };
}

describe("trajectory", () => {
  it("Turn/Step 分组与 chips：2 轮各 2 步、3 次工具调用", () => {
    seq = 0;
    const records = [
      record("session/start", { window: 1000 }, "2026-12-10T00:00:00Z"),
      record("turn/start", {}, "2026-12-10T00:00:01Z"),
      record("user/message", { blocks: [{ type: "text", text: "做两件事" }] }, "2026-12-10T00:00:01Z"),
      record("model/request", { step_id: "s1" }, "2026-12-10T00:00:02Z"),
      record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "先看" }] }, "2026-12-10T00:00:03Z"),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "read", arguments: { file_path: "a.ts" } }, "2026-12-10T00:00:03Z"),
      record("tool/result", { tool_call_id: "c1", outcome: "OK", content: "第一行\n第二行" }, "2026-12-10T00:00:04Z"),
      record("model/request", { step_id: "s2" }, "2026-12-10T00:00:05Z"),
      record("model/response", { step_id: "s2", blocks: [{ type: "text", text: "再看" }] }, "2026-12-10T00:00:06Z"),
      record("tool/call", { step_id: "s2", tool_call_id: "c2", name: "bash", arguments: { command: "ls" } }, "2026-12-10T00:00:06Z"),
      record("tool/result", { tool_call_id: "c2", outcome: "OK", content: "a.ts" }, "2026-12-10T00:00:07Z"),
      record("turn/end", { steps: 2, tool_calls: 2 }, "2026-12-10T00:00:08Z"),
      record("turn/start", {}, "2026-12-10T00:00:10Z"),
      record("model/request", { step_id: "s3" }, "2026-12-10T00:00:11Z"),
      record("model/response", { step_id: "s3", blocks: [{ type: "text", text: "改" }] }, "2026-12-10T00:00:12Z"),
      record("tool/call", { step_id: "s3", tool_call_id: "c3", name: "write", arguments: { file_path: "a.ts" } }, "2026-12-10T00:00:12Z"),
      record("model/request", { step_id: "s4" }, "2026-12-10T00:00:13Z"),
      record("model/response", { step_id: "s4", blocks: [{ type: "text", text: "完成" }] }, "2026-12-10T00:00:14Z"),
      record("turn/end", { steps: 2, tool_calls: 1 }, "2026-12-10T00:00:15Z"),
    ];
    const data = trajectory(records);
    expect(data.turns).toHaveLength(2);
    expect(data.turns[0].steps.map((step) => step.stepId)).toEqual(["s1", "s2"]);
    expect(data.turns[1].steps.map((step) => step.stepId)).toEqual(["s3", "s4"]);
    expect(data.chips).toEqual({ durationS: 15, turns: 2, steps: 4, toolCalls: 3 });
  });

  it("角色标签：SYSTEM/CONTEXT/USER/ASSISTANT/TOOL 各就其位", () => {
    seq = 0;
    const records = [
      record("session/start", {}),
      record("turn/start", {}),
      record("memory/loaded", { scope: "project", kind: "index", content: "(topics/a.md)" }),
      record("user/message", { blocks: [{ type: "text", text: "普通" }] }),
      record("model/request", { step_id: "s1" }),
      record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "答" }] }),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "read", arguments: {} }),
    ];
    const data = trajectory(records);
    const roles = [...data.preamble, ...data.turns.flatMap((turn) => [...turn.rows, ...turn.steps.flatMap((step) => step.rows)])]
      .filter((row) => ["session/start", "memory/loaded", "user/message", "model/response", "tool/call"].includes(row.type))
      .map((row) => [row.type, row.role]);
    expect(roles).toEqual([
      ["session/start", "SYSTEM"],
      ["memory/loaded", "CONTEXT"],
      ["user/message", "USER"],
      ["model/response", "ASSISTANT"],
      ["tool/call", "TOOL"],
    ]);
  });

  it("注入类用户消息算 CONTEXT", () => {
    seq = 0;
    const records = [
      record("turn/start", {}),
      record("user/message", { source: "workspace-instructions", blocks: [{ type: "text", text: "规则" }] }),
      record("user/message", { source: "skill-catalog", blocks: [{ type: "text", text: "技能" }] }),
    ];
    expect(trajectory(records).turns[0].rows.map((row) => row.role)).toEqual(["CONTEXT", "CONTEXT"]);
  });

  it("工具行内联参数 JSON 与配对结果摘要", () => {
    seq = 0;
    const records = [
      record("turn/start", {}),
      record("model/request", { step_id: "s1" }),
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: { command: "echo hi" } }),
      record("tool/result", { tool_call_id: "c1", outcome: "OK", content: "hi\nmore" }),
    ];
    const tool = trajectory(records).turns[0].steps[0].rows.find((row) => row.type === "tool/call");
    expect(tool?.args).toBe('{"command":"echo hi"}');
    expect(tool?.result).toBe("hi");
  });

  it("compaction 请求不新增 Step，其响应不算 ASSISTANT 行", () => {
    seq = 0;
    const records = [
      record("turn/start", {}),
      record("model/request", { step_id: "s1" }),
      record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "答" }] }),
      record("model/request", { step_id: "c1", purpose: "compaction" }),
      record("model/response", { step_id: "c1", purpose: "compaction" }),
    ];
    const data = trajectory(records);
    expect(data.chips.steps).toBe(1);
    expect(data.turns[0].steps).toHaveLength(1);
    expect(data.turns[0].steps[0].rows.map((row) => row.type)).toEqual(["model/response"]);
  });

  it("畸形 payload 不崩：缺 step_id / 非对象参数安全跳过", () => {
    seq = 0;
    const records = [
      record("turn/start", {}),
      record("model/request", {}),
      record("tool/call", { tool_call_id: "c1", name: "read", arguments: "not-an-object" }),
      record("model/response", { blocks: "bad" }),
    ];
    expect(() => trajectory(records)).not.toThrow();
    expect(trajectory(records).turns).toHaveLength(1);
  });
});
