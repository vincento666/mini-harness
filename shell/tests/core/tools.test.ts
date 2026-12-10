import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { applyToolResult, buildToolCard, stepTiming, toolCards } from "../../src/core/tools";

let seq = 0;
function record(type: string, payload: Record<string, unknown>, ts = "2026-12-10T00:00:00Z"): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts, payload };
}

function card(name: string, args: Record<string, unknown>) {
  seq = 0;
  const built = buildToolCard(
    record("tool/call", { step_id: "s1", tool_call_id: "c1", name, arguments: args }),
  );
  if (built === null) throw new Error("card not built");
  return built;
}

describe("tool cards", () => {
  it("按工具名给意图与人话摘要", () => {
    expect(card("bash", { command: "pytest -q\n--x" })).toMatchObject({
      intent: "terminal",
      summary: "命令已执行",
      detail: "pytest -q",
    });
    expect(card("read", { path: "a.ts" })).toMatchObject({ intent: "read", summary: "已读取", detail: "a.ts" });
    expect(card("edit", { path: "a.ts", old_string: "a\nb", new_string: "a\nb\nc" })).toMatchObject({
      intent: "diff",
      summary: "已编辑 1 个文件",
      detail: "a.ts",
      stat: "+3 −2",
    });
    expect(card("nope", {})).toMatchObject({ intent: "generic", summary: "nope 完成" });
  });

  it("成功/失败/取消四态", () => {
    const ok = card("bash", { command: "ls" });
    applyToolResult(ok, record("tool/result", { step_id: "s1", tool_call_id: "c1", outcome: "OK", content: "a" }));
    expect(ok.status).toBe("ok");

    const failed = card("read", { path: "a.ts" });
    applyToolResult(
      failed,
      record("tool/result", { step_id: "s1", tool_call_id: "c1", outcome: "PATH_NOT_FOUND", content: "" }),
    );
    expect(failed.status).toBe("failed");
    expect(failed.summary).toBe("读取失败");

    const cancelled = card("bash", { command: "sleep" });
    applyToolResult(cancelled, record("tool/cancelled", { step_id: "s1", tool_call_id: "c1" }));
    expect(cancelled.status).toBe("cancelled");
  });

  it("审批超时的拒绝不被写成已批准", () => {
    seq = 0;
    const cards = toolCards([
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "write", arguments: { path: "a" } }),
      record("approval/request", { step_id: "s1", tool_call_id: "c1", name: "write", arguments: { path: "a" } }),
      record("approval/response", { step_id: "s1", tool_call_id: "c1", decision: "UNAVAILABLE" }),
      record("tool/result", {
        step_id: "s1",
        tool_call_id: "c1",
        outcome: "DENIED_BY_APPROVAL",
        content: "审批不可用",
      }),
    ]);
    expect(cards[0].status).toBe("failed");
    expect(cards[0].approval).toBe("UNAVAILABLE");
    expect(cards[0].summary).toBe("审批已超时，工具被拒");
  });

  it("一次性返回所有卡并只更新对应 id", () => {
    seq = 0;
    const cards = toolCards([
      record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: {} }),
      record("tool/call", { step_id: "s1", tool_call_id: "c2", name: "read", arguments: { path: "a" } }),
      record("tool/result", { step_id: "s1", tool_call_id: "c2", outcome: "OK", content: "x" }),
    ]);
    expect(cards.map((item) => item.callId)).toEqual(["c1", "c2"]);
    expect(cards[0].status).toBe("running");
    expect(cards[1].status).toBe("ok");
  });

  it("step 时长", () => {
    seq = 0;
    const records = [
      record("step/start", { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      record("step/end", { step_id: "s1" }, "2026-12-10T00:00:01.500Z"),
    ];
    expect(stepTiming(records, "s1")).toBe(1500);
    expect(stepTiming([records[0]], "s1")).toBeNull();
  });
});
