// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import IconButton from "../../src/components/IconButton";

afterEach(cleanup);

describe("IconButton", () => {
  it("纯图标但有可访问名与提示", () => {
    render(<IconButton label="发送" icon="send" onClick={() => {}} testId="btn" />);
    const button = screen.getByTestId("btn");
    expect(button.textContent).toBe("");
    expect(button.getAttribute("aria-label")).toBe("发送");
    expect(button.getAttribute("title")).toBe("发送");
    const svg = button.querySelector("svg");
    expect(svg?.getAttribute("aria-hidden")).toBe("true");
    expect(svg?.getAttribute("focusable")).toBe("false");
    expect(svg?.getAttribute("width")).toBe("16");
    expect(svg?.className).not.toContain("sweep");
  });

  it("dense 命中区 24px，默认 32px", () => {
    render(
      <>
        <IconButton label="紧凑" icon="copy" dense onClick={() => {}} testId="dense" />
        <IconButton label="常规" icon="copy" onClick={() => {}} testId="normal" />
      </>,
    );
    expect(screen.getByTestId("dense").className).toContain("h-6");
    expect(screen.getByTestId("dense").className).toContain("w-6");
    expect(screen.getByTestId("normal").className).toContain("h-8");
    expect(screen.getByTestId("normal").className).toContain("w-8");
  });

  it("禁用时不触发、40% 不透明度且无 hover 反馈", () => {
    const onClick = vi.fn();
    render(<IconButton label="停止" icon="stop" disabled onClick={onClick} testId="stop" />);
    const button = screen.getByTestId("stop");
    expect(button.className).toContain("opacity-40");
    expect(button.className).not.toContain("hover:bg-surface-hover");
    fireEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("busy 写 aria-busy 且图标静止", () => {
    render(<IconButton label="正在取消" icon="stop" busy onClick={() => {}} testId="cancelling" />);
    const button = screen.getByTestId("cancelling");
    expect(button.getAttribute("aria-busy")).toBe("true");
    expect(button.querySelector("svg")?.className).not.toContain("animate-");
  });
});
