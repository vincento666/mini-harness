// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import RightRail from "../../src/components/RightRail";
import type { EventRecord } from "../../src/core/events";
import { initialProjection } from "../../src/core/reduce";
import { useAppStore } from "../../src/stores/app";

let seq = 0;
function record(type: string, payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

const GOAL = record("goal/updated", {
  goal: {
    id: "g1",
    revision: 1,
    objective: "把壳做完",
    phase: "active",
    max_rounds: 8,
    rounds_started: 2,
  },
});

describe("RightRail", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({
      currentSessionId: null,
      projection: initialProjection,
      rightRailOpen: false,
      rightRailTab: "file",
      activeArtifact: null,
      activeFile: null,
      selectedToolCallId: null,
    });
  });

  it("默认折叠；展开后显示目标摘要与四个页签", () => {
    useAppStore.setState({
      projection: { ...initialProjection, records: [GOAL], lastSeq: GOAL.seq },
      rightRailOpen: false,
    });
    render(<RightRail />);
    expect(screen.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "true");
    fireEvent.click(screen.getByTestId("right-rail-toggle"));
    expect(screen.getByTestId("goal-summary")).toHaveTextContent("把壳做完");
    expect(screen.getByTestId("right-tab-file")).toBeInTheDocument();
    expect(screen.getByTestId("right-tab-changes")).toBeInTheDocument();
    expect(screen.getByTestId("right-tab-artifact")).toBeInTheDocument();
    expect(screen.getByTestId("right-tab-tool")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("right-tab-changes"));
    expect(useAppStore.getState().rightRailTab).toBe("changes");
    expect(screen.getByTestId("code-changes")).toBeInTheDocument();
  });

  it("工件页使用鉴权读取渲染源码", async () => {
    localStorage.setItem("minihns.web.token", "tok");
    const request = vi.fn().mockResolvedValue(
      new Response("# 报告", {
        status: 200,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      }),
    );
    vi.stubGlobal("fetch", request);
    useAppStore.setState({
      currentSessionId: "s",
      rightRailOpen: true,
      rightRailTab: "artifact",
      activeArtifact: { path: "out/report.md", title: "报告" },
    });
    render(<RightRail />);
    await waitFor(() => expect(screen.getByTestId("file-line")).toHaveTextContent("# 报告"));
    const url = String(request.mock.calls[0][0]);
    expect(url).toContain("/api/sessions/s/artifacts/out/report.md");
    const init = request.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok");
  });
});
