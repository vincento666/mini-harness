// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../src/App";
import { useAppStore } from "../../src/stores/app";

function json(body: unknown): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

describe("App", () => {
  afterEach(() => {
    cleanup();
    localStorage.clear();
    vi.unstubAllGlobals();
    useAppStore.setState({ phase: "checking", sessions: [], currentSessionId: null });
  });

  it("无令牌且未配 provider 时先显示启动引导，不发任何请求", async () => {
    const request = vi.fn();
    vi.stubGlobal("fetch", request);

    render(<App />);

    expect(await screen.findByTestId("start-dialog")).toBeInTheDocument();
    expect(screen.queryByTestId("token-modal")).toBeNull();
    expect(screen.queryByTestId("app-ready")).toBeNull();
    expect(request).not.toHaveBeenCalled();
  });

  it("ready 时右栏可折叠且为空态", async () => {
    localStorage.setItem("minihns.web.token", "token-for-test");
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/health")) {
          return json({ protocol: 1, features: [], capabilities: {} });
        }
        if (url.endsWith("/api/sessions")) return json({ sessions: [] });
        return json({});
      }),
    );

    render(<App />);

    const rail = await screen.findByTestId("right-rail");
    expect(rail).toHaveAttribute("data-collapsed", "true");
    expect(screen.queryByTestId("right-rail-empty")).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId("right-rail-toggle"));
    expect(screen.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "false");
    expect(screen.getByTestId("right-rail-empty")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("right-rail-toggle"));
    expect(screen.getByTestId("right-rail")).toHaveAttribute("data-collapsed", "true");
    expect(screen.queryByTestId("right-rail-empty")).not.toBeInTheDocument();
  });
});
