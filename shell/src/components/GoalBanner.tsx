import { goalBanner, type GoalSnapshot } from "../core/goals";

interface GoalBannerProps {
  goal: GoalSnapshot;
}

/** 轮末目标终态横幅：只认 durable phase / blocked_reason，不编造 stalled。 */
export default function GoalBanner({ goal }: GoalBannerProps) {
  const view = goalBanner(goal);
  if (view === null) return null;
  return (
    <div
      data-testid="goal-banner"
      data-phase={goal.phase}
      className="rounded border border-neutral-800 px-3 py-2 text-xs text-neutral-300"
    >
      <span className="font-medium text-neutral-100">{view.text}</span>
      {goal.phase === "blocked" ? (
        <span className="pl-2 text-neutral-500">
          {goal.roundsStarted}/{goal.maxRounds}
        </span>
      ) : null}
      {view.detail === null || view.detail === "" ? null : (
        <p className="mt-1 whitespace-pre-wrap text-neutral-500">{view.detail}</p>
      )}
    </div>
  );
}
