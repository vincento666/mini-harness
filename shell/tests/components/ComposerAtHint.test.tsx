// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Composer from "../../src/components/Composer";
import { initialProjection } from "../../src/core/reduce";
import { useAppStore } from "../../src/stores/app";

describe("Composer @ hint", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({ currentSessionId: null, projection: initialProjection, sessions: [] });
  });

  it("输入 @ 只弹说明浮层，零网络请求；Escape 保留草稿", async () => {
    const request = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ commands: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", request);
    useAppStore.setState({
      currentSessionId: "s1",
      sessions: [
        {
          session_id: "s1",
          title: "s1",
          status: "idle",
          workspace: "/tmp",
          created_at: "2026-12-10T00:00:00Z",
          last_seq: 0,
          turns: 0,
          parent_session_id: null,
          depth: 0,
        },
      ],
      projection: initialProjection,
      commands: [],
      commandsError: null,
      drafts: {},
    });
    render(<Composer />);
    await waitFor(() => expect(request).toHaveBeenCalled());
    const before = request.mock.calls.length;

    const input = screen.getByTestId("composer-input");
    fireEvent.change(input, { target: { value: "@" } });
    expect(screen.getByTestId("at-hint")).toHaveTextContent("输入工作区内相对路径，模型会用 read 读取");
    expect(request.mock.calls.length).toBe(before);

    fireEvent.change(input, { target: { value: "@docs/a.md" } });
    fireEvent.keyDown(input, { key: "Escape" });
    expect(screen.queryByTestId("at-hint")).not.toBeInTheDocument();
    expect(input).toHaveValue("@docs/a.md");
  });
});
