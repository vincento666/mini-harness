// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import FileViewer from "../../src/components/FileViewer";
import { useAppStore } from "../../src/stores/app";

function textResponse(body: string): Response {
  return new Response(body, {
    status: 200,
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}

describe("FileViewer", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    useAppStore.setState({ currentSessionId: null });
  });

  it("文本只读渲染并从 #L 定位行", async () => {
    localStorage.setItem("minihns.web.token", "tok");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(textResponse("a\nb\nc")));
    useAppStore.setState({ currentSessionId: "s" });
    render(<FileViewer path="docs/a.md" line={2} />);
    const line = await screen.findByText("b");
    expect(line.closest("[data-testid='file-line']")).toHaveAttribute("data-highlight", "true");
    expect(screen.getByTestId("file-viewer")).not.toHaveTextContent("保存");
  });

  it("415 与 404 的逐字文案", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("", { status: 415 })),
    );
    useAppStore.setState({ currentSessionId: "s" });
    const { rerender } = render(<FileViewer path="a.bin" line={null} />);
    expect(await screen.findByTestId("file-unsupported")).toHaveTextContent("不支持的类型，在终端打开");

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: "ARTIFACT_NOT_FOUND", detail: "x" } }), {
          status: 404,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    rerender(<FileViewer path="missing.md" line={null} />);
    expect(await screen.findByTestId("file-error")).toHaveTextContent("文件不存在");
  });

  it("图片走 blob object URL", async () => {
    const create = vi.fn(() => "blob:one");
    const revoke = vi.fn();
    class StubUrl extends URL {
      static createObjectURL = create;
      static revokeObjectURL = revoke;
    }
    vi.stubGlobal("URL", StubUrl);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(new Blob(["img"], { type: "image/png" }), {
          status: 200,
          headers: { "Content-Type": "image/png" },
        }),
      ),
    );
    useAppStore.setState({ currentSessionId: "s" });
    const { unmount } = render(<FileViewer path="a.png" line={null} />);
    const image = await screen.findByTestId("file-image");
    expect(image).toHaveAttribute("src", "blob:one");
    unmount();
    await waitFor(() => expect(revoke).toHaveBeenCalledWith("blob:one"));
  });
});
