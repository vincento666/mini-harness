"""日程写入计划确认卡的计划存储（进程内存、按 `plan_id` 索引、惰性过期、不落盘）。

ADR-0083 §12 与 2026-12-31 18:3x 裁决：计划正文只存**进程内存**，不落盘、不进会话事件
日志；过期判定**惰性**（读 / 应答 / 执行 / 渲染时比较绝对 deadline）；**不新增独立定时
器**；进程结束即销毁、立刻过期。TTL 由本 change 定为 1800 秒。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Literal

PLAN_TTL_SECONDS = 1800.0
MAX_PLAN_ROWS = 50
MAX_ROUNDS = 3  # 同一会话连续整批否决最多 2 次，第 3 张卡是最后一轮（round = 1 + 连续链长）
MAX_ATTEMPTS_PER_ROW = 3  # 每行单次计划内合计最多 3 次尝试（含首次；冲突调整重试共享）

PlanStatus = Literal["plan", "expired", "rejected", "replaced"]
PlanRow = dict[str, Any]


@dataclass
class Plan:
    """一份已签发、仍可能在内存里的计划正文。"""

    plan_id: str
    session_id: str
    round: int
    status: PlanStatus
    issued_at: float
    expires_at: float
    rows: list[PlanRow]
    # 人提交的决策：row_id → {adopt: bool, to_inbox: bool}；未应答为空。
    decisions: dict[str, dict[str, bool]] = field(default_factory=dict)
    # 凭证消费：row_id → {attempts, succeeded}
    consumed: dict[str, dict[str, Any]] = field(default_factory=dict)
    rejected: bool = False
    opinion: str = ""
    replaced_by: str | None = None


class PlanStore:
    """进程内存计划表：`plan_id` → `Plan`。不落盘、不写日志、进程结束即销毁。"""

    def __init__(self, ttl: float = PLAN_TTL_SECONDS) -> None:
        self._ttl = ttl
        self._plans: dict[str, Plan] = {}

    def create(self, *, plan_id: str, session_id: str, round: int, rows: list[PlanRow]) -> Plan:
        now = time.time()
        plan = Plan(
            plan_id=plan_id,
            session_id=session_id,
            round=round,
            status="plan",
            issued_at=now,
            expires_at=now + self._ttl,
            rows=rows,
        )
        self._plans[plan_id] = plan
        return plan

    def get(self, plan_id: str) -> Plan | None:
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        self._expire_if_needed(plan)
        return plan

    def _expire_if_needed(self, plan: Plan) -> None:
        # 惰性判定：比较绝对 deadline，不靠独立定时器。
        if plan.status == "plan" and time.time() >= plan.expires_at:
            plan.status = "expired"

    def clear(self) -> None:
        """测试与进程收尾用；进程结束内存自然消失。"""
        self._plans.clear()

    def answer(
        self,
        plan_id: str,
        *,
        rows: list[dict[str, Any]],
        reject_all: bool,
        opinion: str = "",
    ) -> tuple[str, Plan | None]:
        """人提交决策。返回 ("ok" | "not_found" | "answered" | "expired", plan)。"""
        plan = self._plans.get(plan_id)
        if plan is None:
            return "not_found", None
        self._expire_if_needed(plan)
        if plan.status == "expired":
            return "expired", plan
        if plan.decisions or plan.rejected or plan.status != "plan":
            return "answered", plan
        if reject_all:
            plan.rejected = True
            plan.status = "rejected"
            plan.opinion = opinion
        else:
            plan.decisions = {
                str(row.get("row_id")): {
                    "adopt": bool(row.get("adopt")),
                    "to_inbox": bool(row.get("to_inbox")),
                }
                for row in rows
                if isinstance(row, dict) and isinstance(row.get("row_id"), str)
            }
        return "ok", plan

    def row_of(self, plan_id: str, row_id: str, *, session_id: str) -> dict[str, Any] | None:
        """取计划行（正文只在内存）：只认同一会话、未过期、状态仍为 `plan` 的计划。"""
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        self._expire_if_needed(plan)
        if plan.status != "plan" or plan.session_id != session_id:
            return None
        return next((r for r in plan.rows if r.get("row_id") == row_id), None)

    def raw_row(self, plan_id: str, row_id: str) -> dict[str, Any] | None:
        """工具侧按 `planId`+`rowId` 取计划行（含 write 正文）：会话已在审批门凭证核验。"""
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        self._expire_if_needed(plan)
        if plan.status != "plan":
            return None
        return next((r for r in plan.rows if r.get("row_id") == row_id), None)

    def decision_of(self, plan_id: str, row_id: str) -> dict[str, bool] | None:
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        return plan.decisions.get(row_id)

    def credential(
        self,
        plan_id: str,
        row_id: str,
        *,
        session_id: str,
        op: str,
        target_id: str | None,
        to_inbox: bool | None,
    ) -> dict[str, Any] | None:
        """核验一条凭证；通过返回计划行（并记一次尝试），不通过返回 None（回落审批门）。

        `op` / `target_id` 缺失时回落为计划行自身的值（调用方只带 `planId`+`rowId` 时，
        写入参数由计划行驱动）；`to_inbox` 给了就必须与人的落 inbox 决策一致（改落 inbox = 越界）。
        """
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        self._expire_if_needed(plan)
        if plan.status != "plan" or plan.session_id != session_id:
            return None
        row = next((r for r in plan.rows if r.get("row_id") == row_id), None)
        if row is None:
            return None
        if op != "" and row.get("op") != op:
            return None
        if target_id is not None and (row.get("target_id") or None) != target_id:
            return None
        decision = plan.decisions.get(row_id)
        if decision is None or not decision.get("adopt"):
            return None
        if to_inbox is not None and bool(decision.get("to_inbox")) != to_inbox:
            return None
        state = plan.consumed.setdefault(row_id, {"attempts": 0, "succeeded": False})
        if state["succeeded"] or state["attempts"] >= MAX_ATTEMPTS_PER_ROW:
            return None
        state["attempts"] += 1
        return row

    def set_before(self, plan_id: str, row_id: str, before: dict[str, Any]) -> None:
        """记写前完整前像（只读快照）：单行撤销按它完整还原。只存内存。"""
        plan = self._plans.get(plan_id)
        if plan is None:
            return
        state = plan.consumed.setdefault(row_id, {"attempts": 0, "succeeded": False})
        state["before"] = before

    def mark_succeeded(
        self,
        plan_id: str,
        row_id: str,
        actual: dict[str, Any] | None = None,
        before: dict[str, Any] | None = None,
    ) -> None:
        """记成功并留下**实际写入参数**与**写前完整前像**（结果回卡可见、单行撤销可还原）。"""
        plan = self._plans.get(plan_id)
        if plan is not None and row_id in plan.consumed:
            plan.consumed[row_id]["succeeded"] = True
            if actual is not None:
                plan.consumed[row_id]["actual"] = actual
            if before is not None:
                plan.consumed[row_id]["before"] = before

    def result_of(self, plan_id: str, row_id: str) -> dict[str, Any] | None:
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        state = plan.consumed.get(row_id)
        if state is None:
            return None
        out: dict[str, Any] = {
            "attempts": state.get("attempts", 0),
            "succeeded": bool(state.get("succeeded")),
        }
        if "actual" in state:
            out["actual"] = state["actual"]
        if "before" in state:
            out["before"] = state["before"]
        out["undone"] = bool(state.get("undone"))
        return out

    def mark_undone(self, plan_id: str, row_id: str) -> bool:
        """单行撤销成功后置「已撤销」：再次点撤销不再做重复补偿。返回是否本次改到。"""
        plan = self._plans.get(plan_id)
        if plan is None:
            return False
        state = plan.consumed.get(row_id)
        if state is None or not state.get("succeeded") or state.get("undone"):
            return False
        state["undone"] = True
        return True

    def view_status(self, plan: Plan) -> str:
        """读路径的展示状态：`plan` / `answered` / `rejected` / `expired` / `replaced`。"""
        if plan.status != "plan":
            return plan.status
        if plan.rejected:
            return "rejected"
        if plan.decisions:
            return "answered"
        return "plan"

    def adjust_row(
        self, plan_id: str, row_id: str, *, session_id: str, patch: dict[str, Any]
    ) -> tuple[str, Plan | None]:
        """计划态「调整时间」：改计划行（时间/时长），并作废该行凭证（采纳重置为 false）。

        只在 `status == "plan"` 且尚未应答时允许。
        返回 ("ok" | "not_found" | "expired" | "answered" | "invalid", plan)。
        """
        plan = self._plans.get(plan_id)
        if plan is None or plan.session_id != session_id:
            return "not_found", None
        self._expire_if_needed(plan)
        if plan.status == "expired":
            return "expired", plan
        if plan.status != "plan" or plan.decisions or plan.rejected:
            return "answered", plan
        row = next((r for r in plan.rows if r.get("row_id") == row_id), None)
        if row is None or row.get("op") == "delete":
            return "invalid", plan
        allowed = ("plainDate", "endsDate", "startsAt", "endsAt", "estimatedMinutes")
        clean = {k: v for k, v in patch.items() if k in allowed}
        if not clean:
            return "invalid", plan
        write = dict(row.get("write") or {})
        write.update(clean)
        row["write"] = write
        display = dict(row.get("display") or {})
        after = dict(display.get("after") or {})
        after.update({k: v for k, v in clean.items() if k != "estimatedMinutes"})
        display["after"] = after
        row["display"] = display
        # 该行凭证作废：人改了待审内容，需重新勾选（新决定走 POST 应答）。
        plan.decisions.pop(row_id, None)
        return "ok", plan

    def snapshot(self, plan_id: str) -> Plan | None:
        """读路径（`GET` 重放）用：惰性过期后返回。"""
        return self.get(plan_id)


PLAN_STORE = PlanStore()


def plan_round(records: list[Any]) -> int:
    """`round` = 1 + 会话日志里连续 `reject_all=true` 的应答链长度。

    不按 `plan_id` 计：换计划内容不能绕过上限。中间出现一次成功提交（`reject_all=false`）
    即把链清零，下一张卡片回到 round 1。
    """
    chain = 0
    for record in reversed(records):
        if getattr(record, "type", None) != "question/answered":
            continue
        payload = getattr(record, "payload", {}) or {}
        if payload.get("kind") != "schedule-plan":
            continue
        if payload.get("reject_all") is True:
            chain += 1
            continue
        break
    return 1 + chain
