// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import TodoDock from "../../src/components/TodoDock";
import type { EventRecord } from "../../src/core/events";
import { initialProjection } from "../../src/core/reduce";
import { useAppStore } from "../../src/stores/app";

let seq = 0;
function record(type: string, payload: Record<string, unknown> = {}): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

function withRecords(records: EventRecord[]): void {
  useAppStore.setState({ projection: { ...initialProjection, records, lastSeq: records.length } });
}

describe("TodoDock", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({ projection: initialProjection });
  });

  it("空表不占 DOM", () => {
    withRecords([]);
    const { container } = render(<TodoDock />);
    expect(container).toBeEmptyDOMElement();
  });

  it("折叠头计数省略零段，展开显示状态图标", () => {
    seq = 0;
    withRecords([
      record("todo/updated", {
        items: [
          { id: "1", text: "a", status: "completed" },
          { id: "2", text: "b", status: "in_progress" },
          { id: "3", text: "c", status: "in_progress" },
        ],
      }),
    ]);
    render(<TodoDock />);
    expect(screen.getByTestId("todo-dock-summary")).toHaveTextContent("1 完成 · 2 进行中");
    expect(screen.getByTestId("todo-dock-summary")).not.toHaveTextContent("待办");

    fireEvent.click(screen.getByTestId("todo-dock-toggle"));
    expect(screen.getAllByLabelText("已完成")).toHaveLength(1);
    expect(screen.getAllByLabelText("进行中")).toHaveLength(2);
    const completed = screen.getAllByTestId("todo-item")[0];
    expect(completed.className).not.toContain("line-through");
    expect(screen.getByTestId("todo-dock")).not.toHaveTextContent("text-green");
  });
});
