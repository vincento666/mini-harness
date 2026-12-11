// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import ReasoningRow from "../../src/components/ReasoningRow";

describe("ReasoningRow", () => {
  afterEach(cleanup);

  it("流式中标题带客户端计时，摘要跟随最新非空行", () => {
    render(<ReasoningRow text={"第一行\n\n第二行"} running seq={1} nowMs={0} />);
    const row = screen.getByTestId("reasoning-row");
    expect(row).toHaveAttribute("data-running", "true");
    expect(screen.getByTestId("reasoning-row-title").textContent).toBe("正在思考");
    expect(row).toHaveTextContent(/正在思考 · \d+s···/);
    expect(row).toHaveTextContent("第二行");
    expect(row).not.toHaveTextContent("第一行");
    expect(screen.getByTestId("reasoning-row-icon").querySelector('[data-testid="kapok-icon"]')).not.toBeNull();

    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(row).toHaveAttribute("data-expanded", "true");
    expect(row).toHaveTextContent("第一行");
    expect(row).toHaveTextContent("第二行");
  });

  it("定稿后摘要回到首个非空行，计时与扫光退场", () => {
    render(<ReasoningRow text={"第一行\n第二行"} running={false} seq={2} nowMs={0} />);
    const row = screen.getByTestId("reasoning-row");
    expect(screen.getByTestId("reasoning-row-title").textContent).toBe("已深度思考");
    expect(row).not.toHaveTextContent("···");
    expect(row).toHaveTextContent("第一行");
    expect(row).not.toHaveTextContent("第二行");
    const icon = screen.getByTestId("reasoning-row-icon").querySelector('[data-testid="kapok-icon"]');
    expect(icon).toHaveAttribute("data-running", "false");
  });

  it("样式扫光只挂在标题上，计时 aria-hidden", () => {
    render(<ReasoningRow text="在想" running seq={3} nowMs={0} />);
    const title = screen.getByTestId("reasoning-row-title");
    expect(title).toHaveAttribute("aria-live", "polite");
    expect(title.className).toContain("status-shimmer");
    const clock = screen.getByTestId("reasoning-row-clock");
    expect(clock).toHaveAttribute("aria-hidden", "true");
  });
});
