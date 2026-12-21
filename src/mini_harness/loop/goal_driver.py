"""目标轮次驱动（M13）：一轮结束后要不要再开一轮，以及开轮要带什么。

判定只看四样：当前快照、进程内的武装位、本轮的 `stop_reason`、连续空转的轮数。
不看时间、不看队列——队列由入口先清（人话优先），见 design D13。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from mini_harness.goals import GoalSnapshot

# 这些收尾不再开新轮：三个是中止/失败，一个是「本轮撞到上下文上限」，
# 一个是「本轮撞到部署声明的团队预算」（C-08 / D11：熔断不续轮）。
# `MAX_STEPS` 故意不在里面：它只表示「这一轮把步数用完了」，不是任务失败——
# 写满一轮应该换一轮继续，否则长任务会在第一轮就被截断（2026-11-25 人裁）。
# 它们与 `turn/end.stop_reason` 的词表同源，只是驱动只关心「还能不能继续往前推」。
NO_CONTINUE_REASONS: frozenset[str] = frozenset(
    {
        "ABORTED",
        "FENCE_DENIED",
        "PROVIDER_ERROR",
        "NETWORK_ERROR",
        "CONTEXT_WINDOW_EXCEEDED",
        "TEAM_BUDGET_EXCEEDED",
    }
)

RoundDecisionKind = Literal["stop", "continue", "exhausted", "awaiting_input", "stalled"]


@dataclass(frozen=True)
class RoundDecision:
    """轮之后的五选一：停、续下一轮、额度用尽、等人回答、本轮空转。"""

    kind: RoundDecisionKind
    goal: GoalSnapshot | None = None
    round: int = 0


def next_round(
    *,
    goal: GoalSnapshot | None,
    armed: bool,
    stop_reason: str,
    question_pending: bool = False,
    idle_rounds: int = 0,
    stall_rounds: int = 0,
    goal_round: bool = True,
) -> RoundDecision:
    """`phase == active` + 已武装 + 该收尾允许继续，才开新轮；到上限则落 blocker。

    `question_pending` 是本轮末尾仍未回答的问题：自动轮次里没人能回答，先停、
    把控制权交回人类；目标保持 `active` 与武装，人的回答轮结束后自动继续（D13）。

    `stall_rounds > 0` 时，连续这么多轮 goal 轮次零工具调用就停自动推进（不改相位，
    只解除武装，D14）。**本参数**缺省 `0`（不给即关闭）；部署策略 `[goal] stall_rounds`
    的缺省是 `2`，由 `settle_turn` 传进来。`0` 完全对齐 DSH：完成只由模型
    `complete` 声明，空转不是停的理由。它只看 goal 轮次；人类轮本来就可以是一句纯回答。
    """
    if goal is None or goal.phase != "active" or not armed:
        return RoundDecision("stop", goal)
    if stop_reason in NO_CONTINUE_REASONS:
        return RoundDecision("stop", goal)
    if goal.rounds_started >= goal.max_rounds:
        return RoundDecision("exhausted", goal, goal.rounds_started + 1)
    if question_pending:
        return RoundDecision("awaiting_input", goal, goal.rounds_started + 1)
    if stall_rounds > 0 and goal_round and idle_rounds >= stall_rounds:
        return RoundDecision("stalled", goal, goal.rounds_started + 1)
    return RoundDecision("continue", goal, goal.rounds_started + 1)
