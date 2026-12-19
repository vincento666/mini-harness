// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import ReasoningRow from "../../src/components/ReasoningRow";

describe("ReasoningRow", () => {
  afterEach(cleanup);

  it("折叠态只留标题：不露正文、不露计时，展开后才出现正文与计时", () => {
    render(<ReasoningRow text={"第一行\n\n第二行"} running seq={1} nowMs={0} />);
    const row = screen.getByTestId("reasoning-row");
    expect(row).toHaveAttribute("data-running", "true");
    expect(screen.getByTestId("reasoning-row-title").textContent).toBe("正在思考");
    expect(row).not.toHaveTextContent("···");
    expect(row).not.toHaveTextContent("第一行");
    expect(row).not.toHaveTextContent("第二行");
    // 展开体不在 DOM：折叠态没有任何正文节点。
    expect(row.querySelector('[role="region"]')).toBeNull();

    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(row).toHaveAttribute("data-expanded", "true");
    expect(row).toHaveTextContent("第一行");
    expect(row).toHaveTextContent("第二行");
    expect(row).toHaveTextContent(/正在思考.*\d+s···/);
    // 思考标题的图标是大脑，不再用系统主题的木棉（UAT-B9）。
    expect(screen.getByTestId("reasoning-row-icon").querySelector('[data-testid="kapok-icon"]')).toBeNull();
    expect(screen.getByTestId("reasoning-row-icon").querySelector("svg")).not.toBeNull();
  });

  it("定稿后折叠态只有「已深度思考」，正文与计时都不进 DOM", () => {
    render(<ReasoningRow text={"第一行\n第二行"} running={false} seq={2} nowMs={0} />);
    const row = screen.getByTestId("reasoning-row");
    expect(screen.getByTestId("reasoning-row-title").textContent).toBe("已深度思考");
    expect(row).not.toHaveTextContent("···");
    expect(row).not.toHaveTextContent("第一行");
    expect(row).not.toHaveTextContent("第二行");
    expect(screen.queryByTestId("reasoning-row-clock")).toBeNull();
    const icon = screen.getByTestId("reasoning-row-icon").querySelector('[data-testid="kapok-icon"]');
    expect(icon).toBeNull();
  });

  it("展开后长行在容器内换行，不横向溢出（UAT-B9）", () => {
    render(<ReasoningRow text={"长" + "x".repeat(400)} running={false} seq={4} nowMs={0} />);
    fireEvent.click(screen.getByRole("button", { expanded: false }));
    const body = screen.getByTestId("reasoning-row").querySelector(".whitespace-pre-wrap");
    expect(body?.className).toContain("overflow-x-hidden");
    expect(body?.className).toContain("[overflow-wrap:anywhere]");
  });

  it("样式扫光只挂在标题上，展开后的计时 aria-hidden", () => {
    render(<ReasoningRow text="在想" running seq={3} nowMs={0} />);
    const title = screen.getByTestId("reasoning-row-title");
    expect(title).toHaveAttribute("aria-live", "polite");
    expect(title.className).toContain("status-shimmer");
    fireEvent.click(screen.getByRole("button", { expanded: false }));
    const clock = screen.getByTestId("reasoning-row-clock");
    expect(clock).toHaveAttribute("aria-hidden", "true");
  });
});
