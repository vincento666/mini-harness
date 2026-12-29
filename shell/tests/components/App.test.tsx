// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../src/App";
import { useAppStore } from "../../src/stores/app";
import { useScheduleStore } from "../../src/stores/schedule";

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

  it("空壳保留「配置模型服务」入口，缺 provider 的失败不抛后端技术错误", async () => {
    localStorage.setItem("minihns.web.token", "token-for-test");
    const request = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/health")) {
        return json({ protocol: 1, features: [], capabilities: {} });
      }
      if (url.endsWith("/api/sessions") && init?.method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              error: { code: "INVALID_ARGUMENT", detail: "--provider mock 需要 --fixture" },
            }),
            { status: 400, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.endsWith("/api/sessions")) return json({ sessions: [] });
      if (url.endsWith("/api/providers")) {
        return json({ providers: [], default_provider_id: null });
      }
      return json({});
    });
    vi.stubGlobal("fetch", request);

    render(<App />);

    expect(await screen.findByTestId("start-dialog")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("start-skip"));

    const entry = await screen.findByTestId("configure-provider");
    fireEvent.click(screen.getByTestId("new-session-open"));

    const error = await screen.findByTestId("create-error");
    expect(error).toHaveTextContent("还没有配置模型服务");
    expect(error).not.toHaveTextContent("fixture");

    // 入口本身能把引导叫回来，不要求刷新或改 localStorage。
    fireEvent.click(entry);
    expect(await screen.findByTestId("start-dialog")).toBeInTheDocument();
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

  it("桌面端左栏可收起并从主区标题栏展开", async () => {
    localStorage.setItem("minihns.web.token", "token-for-test");
    useScheduleStore.setState({ open: false });
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/health")) return json({ protocol: 1, features: [], capabilities: {} });
      if (url.endsWith("/api/sessions")) return json({ sessions: [] });
      return json({});
    }));
    render(<App />);
    await screen.findByTestId("app-ready");
    fireEvent.click(screen.getByTestId("schedule-open"));
    fireEvent.click(screen.getByTestId("sidebar-collapse"));
    expect(document.querySelector(".app")).toHaveClass("side-collapsed");
    fireEvent.click(screen.getByTestId("sidebar-expand"));
    expect(document.querySelector(".app")).not.toHaveClass("side-collapsed");
    useScheduleStore.setState({ open: false });
  });
});
