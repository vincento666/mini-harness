// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import SessionCanvas from "../../src/components/SessionCanvas";
import { useAppStore } from "../../src/stores/app";

function record(type: string, seq: number, payload: Record<string, unknown>): EventRecord {
  return {
    schema_version: 2,
    type,
    session_id: "s-test",
    seq,
    ts: "2026-12-10T00:00:00Z",
    payload,
  };
}

describe("SessionCanvas", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({ currentSessionId: null, sessions: [], projection: { lastSeq: -1, records: [], foldedTurns: 0 } });
  });

  it("assistant 消息被打断时渲染「被打断」标记", () => {
    const records = [
      record("turn/start", 0, {}),
      record("model/request", 1, {}),
      record(
        "model/response",
        2,
        { blocks: [{ type: "text", text: "半截回复" }], step_id: "s1", interrupted: true },
      ),
    ];
    useAppStore.setState({
      currentSessionId: "s-test",
      projection: { lastSeq: 2, records, foldedTurns: 0 },
    });

    render(<SessionCanvas />);

    const row = screen.getByTestId("message-row");
    expect(row).toHaveTextContent("半截回复");
    expect(row).toHaveTextContent("被打断");
  });
});
