// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import MessageActions from "../../src/components/MessageActions";

afterEach(() => {
  cleanup();
});

describe("MessageActions", () => {
  it("用户气泡下先时间后动作：时间在复制之前，右对齐由外层定", () => {
    render(
      <MessageActions
        text="正文"
        seq={7}
        onJump={() => undefined}
        time={new Date(2026, 11, 15, 17, 0).toISOString()}
      />,
    );

    const bar = screen.getByTestId("message-actions");
    const ids = Array.from(bar.children).map((child) => child.getAttribute("data-testid") ?? "");
    expect(ids).toEqual(["message-time", "message-copy", "message-source"]);
    const time = screen.getByTestId("message-time");
    expect(time.textContent).toBe("12 月 15 日 17:00");
    expect(time.getAttribute("datetime")).toBe(new Date(2026, 11, 15, 17, 0).toISOString());
  });

  it("没有时间或时间坏值时不渲染时间行", () => {
    const { rerender } = render(<MessageActions text="正文" seq={null} onJump={() => undefined} />);
    expect(screen.queryByTestId("message-time")).toBeNull();

    rerender(<MessageActions text="正文" seq={null} onJump={() => undefined} time="not-a-date" />);
    expect(screen.queryByTestId("message-time")).toBeNull();
  });

  it("复制成功后按钮换成对勾并出反馈", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    render(<MessageActions text="正文" seq={null} onJump={() => undefined} />);

    screen.getByTestId("message-copy").click();
    await vi.waitFor(() => {
      expect(screen.getByTestId("message-copy").getAttribute("aria-label")).toBe("已复制");
    });
    expect(writeText).toHaveBeenCalledWith("正文");
    expect(screen.getByTestId("copy-feedback")).not.toBeNull();
  });
});
