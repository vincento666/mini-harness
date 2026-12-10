// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../src/App";

describe("App", () => {
  afterEach(() => {
    localStorage.clear();
    vi.unstubAllGlobals();
  });

  it("无令牌时显示令牌弹窗且不发任何请求", async () => {
    const request = vi.fn();
    vi.stubGlobal("fetch", request);

    render(<App />);

    expect(await screen.findByTestId("token-modal")).toBeInTheDocument();
    expect(request).not.toHaveBeenCalled();
  });
});
