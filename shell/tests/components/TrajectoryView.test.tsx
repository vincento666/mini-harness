// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EventRecord } from "../../src/core/events";
import TrajectoryView from "../../src/components/TrajectoryView";

let seq = 0;
function record(type: string, payload: Record<string, unknown> = {}, ts = "2026-12-10T00:00:00Z"): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts, payload };
}

function records(): EventRecord[] {
  seq = 0;
  return [
    record("session/start", {}, "2026-12-10T00:00:00Z"),
    record("turn/start", {}, "2026-12-10T00:00:01Z"),
    record("memory/loaded", { scope: "project", kind: "index", content: "(topics/a.md)" }, "2026-12-10T00:00:01Z"),
    record("user/message", { blocks: [{ type: "text", text: "做两件事" }] }, "2026-12-10T00:00:01Z"),
    record("model/request", { step_id: "s1" }, "2026-12-10T00:00:02Z"),
    record("model/response", { step_id: "s1", blocks: [{ type: "text", text: "先看" }], usage: { input_tokens: 1, output_tokens: 10 } }, "2026-12-10T00:00:03Z"),
    record("tool/call", { step_id: "s1", tool_call_id: "c1", name: "bash", arguments: { command: "ls" } }, "2026-12-10T00:00:04Z"),
    record("tool/result", { tool_call_id: "c1", outcome: "OK", content: "a.ts" }, "2026-12-10T00:00:05Z"),
    record("turn/end", { steps: 1, tool_calls: 1 }, "2026-12-10T00:00:06Z"),
  ];
}

describe("TrajectoryView", () => {
  afterEach(cleanup);

  it("chips 与 Turn/Step 分组正确", () => {
    render(<TrajectoryView records={records()} onSelectTool={() => {}} />);
    expect(screen.getByTestId("chip-duration")).toHaveTextContent("6s");
    expect(screen.getByTestId("chip-turns")).toHaveTextContent("1");
    expect(screen.getByTestId("chip-steps")).toHaveTextContent("1");
    expect(screen.getByTestId("chip-tools")).toHaveTextContent("1");
    expect(screen.getAllByTestId("trajectory-turn")).toHaveLength(1);
    expect(screen.getByTestId("trajectory-step")).toHaveAttribute("data-step-id", "s1");
    expect(screen.getByTestId("step-speed")).toHaveTextContent("tok/s");
  });

  it("五种角色标签互不相同，工具行内联参数与结果并可点击打开", () => {
    const onSelectTool = vi.fn();
    render(<TrajectoryView records={records()} onSelectTool={onSelectTool} />);
    const roles = [...screen.getAllByTestId("trajectory-row"), ...screen.getAllByTestId("trajectory-tool")].map(
      (row) => row.getAttribute("data-role"),
    );
    expect(new Set(roles)).toEqual(new Set(["SYSTEM", "CONTEXT", "USER", "ASSISTANT", "TOOL"]));

    const tool = screen.getByTestId("trajectory-tool");
    expect(tool).toHaveTextContent('{"command":"ls"}');
    expect(tool).toHaveTextContent("a.ts");
    fireEvent.click(tool);
    expect(onSelectTool).toHaveBeenCalledWith("c1");
  });
});
