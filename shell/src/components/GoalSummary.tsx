import { useState } from "react";
import type { GoalSnapshot } from "../core/goals";
import { goalPhaseLabel } from "../core/goals";

interface GoalSummaryProps {
  goal: GoalSnapshot;
}

/** 右栏页签上方的目标摘要：objective / phase / 进度，可折叠；只做行内展开。 */
export default function GoalSummary({ goal }: GoalSummaryProps) {
  const [expanded, setExpanded] = useState(false);
  return (
    <section data-testid="goal-summary" className="border-b border-neutral-800 pb-2 text-xs">
      <button
        type="button"
        data-testid="goal-summary-toggle"
        aria-expanded={expanded}
        onClick={() => setExpanded((value) => !value)}
        className="flex w-full items-center gap-2 text-left text-neutral-300 hover:text-neutral-100"
      >
        <span aria-hidden="true">{expanded ? "▾" : "▸"}</span>
        <span className="min-w-0 flex-1 truncate">{goal.objective}</span>
        <span data-testid="goal-progress" className="shrink-0 text-neutral-500">
          {goal.roundsStarted}/{goal.maxRounds}
        </span>
        <span className="shrink-0 text-neutral-500">{goalPhaseLabel(goal.phase)}</span>
      </button>
      {expanded ? (
        <div data-testid="goal-summary-detail" className="mt-1 space-y-1 text-neutral-500">
          <p>{goal.objective}</p>
          <p>
            相位：{goal.phase} · 轮次 {goal.roundsStarted}/{goal.maxRounds}
          </p>
          {goal.blockedReason === null ? null : (
            <p>
              {goal.blockedReason.code}
              {goal.blockedReason.message === "" ? null : `：${goal.blockedReason.message}`}
            </p>
          )}
        </div>
      ) : null}
    </section>
  );
}
