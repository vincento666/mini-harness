// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import ReasoningRow from "../../src/components/ReasoningRow";

describe("ReasoningRow", () => {
  afterEach(cleanup);

  it("流式中摘要跟随最新非空行，展开后显示全文", () => {
    render(<ReasoningRow text={"第一行\n\n第二行"} running seq={1} />);
    const row = screen.getByTestId("reasoning-row");
    expect(row).toHaveTextContent("正在思考");
    expect(row).toHaveTextContent("第二行");
    expect(row).not.toHaveTextContent("第一行");

    fireEvent.click(screen.getByRole("button", { expanded: false }));
    expect(row).toHaveAttribute("data-expanded", "true");
    expect(row).toHaveTextContent("第一行");
    expect(row).toHaveTextContent("第二行");
  });

  it("定稿后摘要回到首个非空行", () => {
    render(<ReasoningRow text={"第一行\n第二行"} running={false} seq={2} />);
    const row = screen.getByTestId("reasoning-row");
    expect(row).toHaveTextContent("已深度思考");
    expect(row).toHaveTextContent("第一行");
    expect(row).not.toHaveTextContent("第二行");
  });
});
