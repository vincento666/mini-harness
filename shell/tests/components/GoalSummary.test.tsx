// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import GoalBanner from "../../src/components/GoalBanner";
import GoalSummary from "../../src/components/GoalSummary";
import TurnRoundDivider from "../../src/components/TurnRoundDivider";
import type { GoalSnapshot } from "../../src/core/goals";

function goal(overrides: Partial<GoalSnapshot> = {}): GoalSnapshot {
  return {
    id: "g1",
    revision: 1,
    objective: "把壳做完",
    phase: "active",
    maxRounds: 8,
    roundsStarted: 3,
    blockedReason: null,
    ...overrides,
  };
}

describe("Goal components", () => {
  afterEach(cleanup);

  it("摘要显示 objective、相位与进度且可折叠", () => {
    render(<GoalSummary goal={goal()} />);
    expect(screen.getByTestId("goal-summary")).toHaveTextContent("把壳做完");
    expect(screen.getByTestId("goal-progress")).toHaveTextContent("3/8");
    expect(screen.queryByTestId("goal-summary-detail")).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId("goal-summary-toggle"));
    expect(screen.getByTestId("goal-summary-detail")).toHaveTextContent("相位：active");
  });

  it("终态横幅逐字", () => {
    const { rerender } = render(<GoalBanner goal={goal({ phase: "paused" })} />);
    expect(screen.getByTestId("goal-banner")).toHaveTextContent("目标已暂停");
    rerender(<GoalBanner goal={goal({ phase: "blocked", blockedReason: { code: "round-limit", message: "到顶" } })} />);
    expect(screen.getByTestId("goal-banner")).toHaveTextContent("已用尽");
    expect(screen.getByTestId("goal-banner")).toHaveTextContent("3/8");
    rerender(<GoalBanner goal={goal({ phase: "complete" })} />);
    expect(screen.getByTestId("goal-banner")).toHaveTextContent("目标已完成");
    rerender(<GoalBanner goal={goal()} />);
    expect(screen.queryByTestId("goal-banner")).not.toBeInTheDocument();
  });

  it("轮次分隔线格式", () => {
    render(<TurnRoundDivider round={4} cap={8} />);
    expect(screen.getByTestId("turn-round-divider")).toHaveTextContent("[目标轮 4/8]");
  });
});
