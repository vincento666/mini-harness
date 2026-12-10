// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import CodeChangesPanel from "../../src/components/CodeChangesPanel";
import type { EventRecord } from "../../src/core/events";
import { initialProjection } from "../../src/core/reduce";
import { useAppStore } from "../../src/stores/app";

let seq = 0;
function record(type: string, payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

function setup(records: EventRecord[]): void {
  useAppStore.setState({
    projection: { ...initialProjection, records, lastSeq: records.length },
    diffSelection: null,
  });
}

describe("CodeChangesPanel", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({ projection: initialProjection, diffSelection: null });
  });

  it("bash 盲区提示常驻，空集合不显示错误页", () => {
    setup([
      record("tool/call", { tool_call_id: "b1", name: "bash", arguments: { command: "echo" } }),
      record("tool/result", { tool_call_id: "b1", outcome: "OK", content: "" }),
    ]);
    render(<CodeChangesPanel />);
    expect(screen.getByTestId("code-changes-blind")).toHaveTextContent("bash 修改不计入变更统计");
    expect(screen.getByTestId("code-changes-empty")).toBeInTheDocument();
  });

  it("三层视图与行级 +n −n", () => {
    seq = 0;
    setup([
      record("tool/call", { tool_call_id: "r1", name: "read", arguments: { file_path: "a.txt" } }),
      record("tool/result", { tool_call_id: "r1", outcome: "OK", content: "1: a\n2: b\n3: c" }),
      record("tool/call", {
        tool_call_id: "w1",
        name: "write",
        arguments: { file_path: "a.txt", content: "a\nb\nx\ny\nz" },
      }),
      record("tool/result", { tool_call_id: "w1", outcome: "OK", content: "" }),
    ]);
    render(<CodeChangesPanel />);
    const file = screen.getByTestId("change-file");
    expect(file).toHaveTextContent("a.txt");
    expect(file).toHaveTextContent("+3 −1");
    expect(screen.queryByTestId("no-baseline")).not.toBeInTheDocument();
    expect(screen.getAllByTestId("diff-row").filter((row) => row.dataset.type === "add")).toHaveLength(3);

    fireEvent.click(file);
    expect(useAppStore.getState().diffSelection).toBe("a.txt");
  });

  it("无基线显示提示且删除行为零", () => {
    seq = 0;
    setup([
      record("tool/call", {
        tool_call_id: "w1",
        name: "write",
        arguments: { file_path: "new.txt", content: "x\ny" },
      }),
      record("tool/result", { tool_call_id: "w1", outcome: "OK", content: "" }),
    ]);
    render(<CodeChangesPanel />);
    expect(screen.getByTestId("no-baseline")).toHaveTextContent("没有读取基线，无法比较");
    expect(screen.getAllByTestId("diff-row").filter((row) => row.dataset.type === "del")).toHaveLength(0);
  });
});
