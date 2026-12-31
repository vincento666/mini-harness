"""工具派发管线：校验 → 围栏与 approval → 执行。任一环节的失败都是结果。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from mini_harness.provider.contract import ToolCall
from mini_harness.tools.command_runner import SandboxUnavailable
from mini_harness.tools.fences import (
    ApprovalDecision,
    ApprovalGate,
    DispatchContext,
    FenceCode,
    judge_fence,
    path_key,
)
from mini_harness.tools.registry import ToolCatalog, ToolResult


@dataclass(frozen=True)
class DispatchOutcome:
    """一次派发的全部结论：给 `tool/result` 的结果，加上要不要写 `approval/*` 与 `error/fence`。

    `path` 与 `raw_path` 是围栏拒绝时写进 `error/fence` 的两个路径字段。
    """

    result: ToolResult
    approval: ApprovalDecision | None = None
    fence_code: FenceCode | None = None
    path: str | None = None
    raw_path: str | None = None
    # 这次调用是否批准了计划退出；步循环据此写 `plan/mode {active: false}`。
    plan_exit: bool = False


# 计划模式只硬拦「执行体的存续」三条：新建（`subagent` / `team_spawn`）与终止（`team_stop`）。
# 写类工具不在这里：它们由 approval、`read-only` 档位、工作区边界、写前必读 + CAS 与写作用域
# 租约各自执法（ADR-0077）。这三条不是写操作，所以下面的拒绝文案说的是「派生或终止执行体」。
PLAN_BLOCKED_TOOLS: frozenset[str] = frozenset({"subagent", "team_spawn", "team_stop"})

# 「要问人」的落盘钩子：提问之前先写 `approval/request`，写不进去就不问人（ADR-0002 第 9 条）。
# 第二个入参是审批简报（A-7）：工具现算出来的四类信息，随 `approval/request` 一起落盘。
ApprovalAsked = Callable[[ToolCall, str | None], bool]


async def dispatch_tool_call(
    call: ToolCall,
    registry: ToolCatalog,
    context: DispatchContext,
    approval_gate: ApprovalGate,
    on_approval_request: ApprovalAsked | None = None,
    on_stage: Callable[[str], None] | None = None,
) -> DispatchOutcome:
    """按六个环节固定顺序判定。校验失败不做围栏判定，围栏拒绝不执行。"""
    stages = on_stage if on_stage is not None else (lambda _name: None)

    def finished(outcome: DispatchOutcome) -> DispatchOutcome:
        stages("result")
        return outcome

    stages("pre-execute")
    definition = registry.lookup(call.name)
    if definition is None:
        return finished(
            DispatchOutcome(
                ToolResult(outcome="UNKNOWN_TOOL", content=f"未注册的工具：{call.name}")
            )
        )
    # 按名整只拦：列进集合就拦，不看该工具的 `per_call_mutates`——计划拦截是「不派生、不终止
    # 执行体」的硬约束，不该因为某个成员的入参可能只读就豁免（否则新成员会静默绕过）。
    if context.plan_active and definition.name in PLAN_BLOCKED_TOOLS:
        return finished(
            DispatchOutcome(
                ToolResult(
                    outcome="DENIED_BY_PLAN",
                    content="计划模式：先提交计划并获批准，再派生或终止执行体。",
                )
            )
        )

    try:
        args = definition.args_model.model_validate(call.arguments)
    except ValidationError as exc:
        return finished(
            DispatchOutcome(
                ToolResult(
                    outcome="TOOL_ARGS_INVALID", content=f"工具 {call.name} 的入参不合法：{exc}"
                )
            )
        )

    if definition.requires_network and not context.network_access:
        # 联网权限关闭：网络类工具在派发前拒绝，不执行、不重试，也不走审批。
        return finished(
            DispatchOutcome(
                ToolResult(
                    outcome="NETWORK_DISABLED",
                    content="无法联网：当前会话已关闭联网权限",
                )
            )
        )

    mutates = definition.mutates and args.mutates()

    if call.name == "exit_plan_mode":
        if not context.plan_active:
            return finished(
                DispatchOutcome(ToolResult("TOOL_ARGS_INVALID", "计划模式未开启，不能提交计划"))
            )
        if on_approval_request is not None and not on_approval_request(call, None):
            return finished(DispatchOutcome(ToolResult("TOOL_IO_FAILED", "计划复核写不进日志")))
        plan_approval = await approval_gate.request(
            tool_call_id=call.id, tool_name=call.name, detail="计划复核"
        )
        if plan_approval != "APPROVED":
            return finished(
                DispatchOutcome(
                    ToolResult(
                        "DENIED_BY_APPROVAL",
                        "人拒绝了这份计划，仍在计划模式"
                        if plan_approval == "DENIED"
                        else "问不到人复核计划，仍在计划模式",
                    ),
                    approval=plan_approval,
                    fence_code=_approval_denial_code(plan_approval),
                )
            )
        result = await definition.run(args, replace(context, tool_call_id=call.id))
        return finished(DispatchOutcome(result, approval=plan_approval, plan_exit=True))

    stages("guard")
    decision = judge_fence(context, raw_path=args.target_path(), mutates=mutates)
    if decision.outcome == "DENIED":
        return finished(
            DispatchOutcome(
                ToolResult(outcome="DENIED_BY_FENCE", content=decision.detail),
                fence_code=decision.code,
                path=decision.path,
                raw_path=decision.raw_path,
            )
        )

    approval: ApprovalDecision | None = None
    credential: tuple[str, str] | None = None
    if decision.outcome == "NEEDS_APPROVAL":
        # A-7：工具给了简报钩子就在提问前现算，审批内容与落盘的 `approval/request` 一起带上。
        brief = (
            None
            if definition.approval_brief is None
            else await definition.approval_brief(args, context)
        )
        question = decision.detail or args.approval_detail()
        if brief:
            question = f"{question}\n{brief}" if question else brief
        if on_approval_request is not None and not on_approval_request(call, brief):
            return finished(
                DispatchOutcome(
                    ToolResult(
                        outcome="TOOL_IO_FAILED",
                        content=f"工具 {call.name} 的 approval 记录写不进日志",
                    )
                )
            )
        # 确认卡凭证（ADR-0083 §3）：审批门一侧、每次派发逐次核验；通过则免逐条提问。
        # 核验不通过（未采纳 / 过期 / 整批否决 / 伪造引用 / 已消费 / 越界）一律照常问人。
        credential = _consume_plan_credential(call.name, args, context)
        if credential is not None:
            approval = "APPROVED"
        else:
            approval = await approval_gate.request(
                tool_call_id=call.id, tool_name=definition.name, detail=question
            )
        if approval != "APPROVED":
            return finished(
                DispatchOutcome(
                    ToolResult(
                        outcome="DENIED_BY_APPROVAL",
                        content=f"没有获得批准：{question}",
                    ),
                    approval=approval,
                    fence_code=_approval_denial_code(approval),
                    path=decision.path,
                    raw_path=decision.raw_path,
                )
            )

    # 写作用域租约（BL-01）：围栏与 approval 都通过之后、执行之前取租；没有会话即不取租。
    leases = context.leases
    raw_target = args.target_path()
    lease_path: str | None = None
    lease_owner: str | None = None
    if mutates and raw_target is not None and leases is not None and context.session is not None:
        lease_path = path_key(context.workspace, raw_target)
        lease_owner = context.session.log.session_id
        conflict = await leases.acquire(
            path=lease_path,
            owner=lease_owner,
            parent=context.session.settings.parent_session_id,
            tool=definition.name,
        )
        if conflict is not None:
            # 复用结果词但不套用围栏的终止语义：`fence_code` 保持 `None`（ADR-0076）。
            return finished(
                DispatchOutcome(
                    ToolResult(
                        outcome="DENIED_BY_FENCE",
                        content=(
                            f"文件 {raw_target} 正被会话 {conflict.holder[:8]} 的 "
                            f"{conflict.tool} 写入，等待 {conflict.waited:g} 秒后仍未释放；"
                            "稍后重试或换别的文件。"
                        ),
                    ),
                    approval=approval,
                )
            )

    try:
        stages("execute")
        # 每次调用都带上自己的身份：子会话的 `session/start` 靠它与父结果对上（M12）。
        result = await definition.run(args, replace(context, tool_call_id=call.id))
        if credential is not None and result.outcome == "OK":
            # 已成功执行的行不允许同 plan_id 重跑（ADR-0083 G2 / 越界必须重新勾选），
            # 并把**实际写入参数**留在计划行上（结果回卡可见）。
            _mark_plan_credential_succeeded(credential, args, result)
    except TimeoutError as exc:
        # `TimeoutError` 是 `OSError` 的子类：这一条 MUST 排在 `OSError` 之前。
        return finished(
            DispatchOutcome(
                ToolResult(outcome="TOOL_TIMEOUT", content=f"工具 {call.name} 执行超时：{exc}"),
                approval=approval,
            )
        )
    except asyncio.CancelledError:
        # ADR-0007：取消打断正在执行的调用，它也是结果；步循环随后写 `tool/cancelled` 并收尾。
        return finished(
            DispatchOutcome(
                ToolResult(outcome="TOOL_CANCELLED", content=f"工具 {call.name} 的执行被打断"),
                approval=approval,
            )
        )
    except OSError as exc:
        # 不变量 B：执行区间的 I/O 失败也是结果，不抛异常打断步。
        return finished(
            DispatchOutcome(
                ToolResult(
                    outcome="TOOL_IO_FAILED", content=f"工具 {call.name} 读写文件失败：{exc}"
                ),
                approval=approval,
            )
        )
    except SandboxUnavailable as exc:
        # fail closed：没有受限 runner 就拒绝，绝不回退到未隔离执行。
        return finished(
            DispatchOutcome(
                ToolResult(
                    outcome="DENIED_BY_FENCE",
                    content=f"没有可用的受限命令执行器：{exc}",
                ),
                approval=approval,
                fence_code="SANDBOX_UNAVAILABLE",
            )
        )
    finally:
        # 持有期就是这一次调用：正常返回、结果词失败、异常与取消都在这里释放。
        if lease_path is not None and lease_owner is not None and leases is not None:
            leases.release(path=lease_path, owner=lease_owner)

    if result.outcome != "OK":
        return finished(DispatchOutcome(result, approval=approval))
    stages("post-execute")
    stages("finalizeContent")
    result = _finalize_content(result, definition.name, context.workspace)
    return finished(DispatchOutcome(result, approval=approval))


def _finalize_content(result: ToolResult, tool_name: str, workspace: Path) -> ToolResult:
    """最终内容收尾：bash 的尾部策略与其它工具的头尾剪枝都只在这里做。"""
    if result.outcome != "OK":
        return result
    if tool_name == "bash":
        from mini_harness.tools.bash_tools import bound_bash_content

        try:
            return ToolResult(
                outcome=result.outcome,
                content=bound_bash_content(result.content, workspace),
            )
        except OSError as exc:
            return ToolResult(outcome="TOOL_IO_FAILED", content=f"bash 结果 spill 失败：{exc}")
    if tool_name == "read":
        # read 有自己的 capped window + offset 续读约定，剪枝会造成 read → spill → read 循环。
        return result
    if tool_name == "read":
        # read 有自己的 capped window + offset 续读约定，剪枝会造成 read → spill → read 循环。
        return result
    from mini_harness.tools.retention import prune_tool_content

    content, pruned = prune_tool_content(result.content, tool_name, workspace)
    if pruned is None:
        return result
    return ToolResult(outcome=result.outcome, content=content, meta={"pruned": pruned})


def _approval_denial_code(approval: ApprovalDecision) -> FenceCode:
    """「人拒了」与「问不到人」共用结果词 `DENIED_BY_APPROVAL`，但 `error/fence.code` 要分开。"""
    return "APPROVAL_DENIED" if approval == "DENIED" else "APPROVAL_UNAVAILABLE"


# 确认卡覆盖的写工具（ADR-0083 §4.1）：只有这三类 item 写可消费凭证。
_PLAN_WRITE_OPS = {
    "schedule_create_item": "create",
    "schedule_update_item": "update",
    "schedule_delete_item": "delete",
}


# 同一 intent 内可调的字段（冲突后调整重试）：时间 / 时长。其余字段显式改了就超出 intent。
_PLAN_TUNABLE_FIELDS = ("plainDate", "endsDate", "startsAt", "endsAt", "estimatedMinutes")


def _plan_drift(args: Any, row: dict[str, Any]) -> bool:
    """显式传入的非时间/时长字段与计划行不同 → 越界（无冲突码的自主改参数同样越界）。"""
    explicit: set[str] = set(getattr(args, "model_fields_set", set()) or set())
    raw_write = row.get("write")
    write: dict[str, Any] = raw_write if isinstance(raw_write, dict) else {}
    skip = {"planId", "rowId", "toInbox", "id", "expectedVersion", *_PLAN_TUNABLE_FIELDS}
    for key in explicit:
        if key in skip:
            continue
        if getattr(args, key, None) != write.get(key):
            return True
    return False


def _consume_plan_credential(
    call_name: str, args: Any, context: DispatchContext
) -> tuple[str, str] | None:
    """审批门一侧的确认卡凭证核验（ADR-0083 §3.2）：通过返回 (plan_id, row_id)。

    核验条件（全部满足才通过；任一不满足返回 None → 回落为普通审批门，不静默放行）：
    计划在内存且未过期 / 未整批否决 / 未被取代、同一会话、该行 `adopt=true`、
    同 intent（同一目标条目 + 同一操作类型）、`toInbox` 与人的决策一致、未成功执行且未超重试上限。
    **写入参数由计划行驱动**（计划正文不进日志）：`id` / `toInbox` 缺省时按计划行取值，
    给了就必须一致。
    """
    from mini_harness.tools.schedule_plan import PLAN_STORE

    plan_id = getattr(args, "planId", None)
    row_id = getattr(args, "rowId", None)
    if not isinstance(plan_id, str) or not isinstance(row_id, str):
        return None
    op = _PLAN_WRITE_OPS.get(call_name)
    if op is None or context.session is None:
        return None
    explicit: set[str] = set(getattr(args, "model_fields_set", set()) or set())
    target_id = getattr(args, "id", None) if op != "create" else None
    if not isinstance(target_id, str):
        target_id = None
    to_inbox = None
    if op != "delete" and "toInbox" in explicit:
        to_inbox = bool(getattr(args, "toInbox", False))
    row = PLAN_STORE.credential(
        plan_id,
        row_id,
        session_id=context.session.log.session_id,
        op=op,
        target_id=target_id,
        to_inbox=to_inbox,
    )
    if row is None:
        return None
    if _plan_drift(args, row):
        return None
    return (plan_id, row_id)


def _mark_plan_credential_succeeded(
    credential: tuple[str, str], args: Any, result: ToolResult | None = None
) -> None:
    from mini_harness.tools.schedule_plan import PLAN_STORE

    plan_id, row_id = credential
    row = PLAN_STORE.raw_row(plan_id, row_id)
    actual: dict[str, Any] = dict((row or {}).get("write") or {})
    explicit: set[str] = set(getattr(args, "model_fields_set", set()) or set())
    for key, value in args.model_dump(mode="json", exclude_none=True).items():
        if key in ("planId", "rowId"):
            continue
        if key in explicit or key not in actual:
            actual[key] = value
    if "toInbox" in explicit or "toInbox" not in actual:
        actual["toInbox"] = bool(getattr(args, "toInbox", False))
    target = (row or {}).get("target_id")
    if isinstance(target, str) and not actual.get("id"):
        actual["id"] = target
    if result is not None:
        # 写入后的真实条目 id（新建行的单行撤销要按它撤）。
        try:
            body = json.loads(result.content)
        except ValueError:
            body = None
        item = body.get("item") if isinstance(body, dict) else None
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            actual["item_id"] = item["id"]
    PLAN_STORE.mark_succeeded(plan_id, row_id, actual)
