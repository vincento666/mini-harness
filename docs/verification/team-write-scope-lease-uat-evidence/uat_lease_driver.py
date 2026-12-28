"""UAT 驱动（5.2）：独立会话所写，不进产品代码，不改 `src/`。

它只做三件事：
1. 用真实 turn loop / 真实 dispatch / 真实宿主装配跑「两个成员写同一文件」的用户动作；
2. 把每个场次的实测值与日志路径写成 JSON 证据；
3. 唯一的注入是**执行时长**（`file_tools.write_file` / `edit_file` 外再包一层 sleep），
   目的是让两次写在时间上重叠；租约表、dispatch 与 turn loop 一行未改。

时长注入按「会话 id + 路径」定位：只让**持有者**慢，后到者的耗时因此能直接读成
「等待了多久」（等待发生在执行段之前）。

跑法：
    PYTHONPATH=tests UV_FROZEN=1 uv run --frozen python \
        docs/verification/team-write-scope-lease-uat-evidence/uat_lease_driver.py
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from mini_harness.events import read_events
from mini_harness.loop import ENTRY_RUN, SessionEnv, run_session_env
from mini_harness.memory import FileMemoryStore
from mini_harness.provider import FixtureProvider
from mini_harness.session import delegation as delegation_module
from mini_harness.session.delegation import DelegationState, WriteLeaseTable
from mini_harness.tools import ToolRegistry, file_tools
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from tool_harness import DEFAULT_TEST_COMPONENTS, build_session_env

HERE = Path(__file__).resolve().parent
SESSIONS = HERE / "sessions"
WS = HERE / "workspaces"

# ---- 时长注入：只在执行段 sleep，不碰租约与派发 ----
_ORIG_WRITE = file_tools.write_file
_ORIG_EDIT = file_tools.edit_file
DELAYS: dict[tuple[str, str], float] = {}


def _delay_for(session_id: str, raw_path: str) -> float:
    return DELAYS.get((session_id, raw_path), 0.0)


async def _slow_write(args: Any, context: Any) -> Any:
    session = context.session
    session_id = "" if session is None else session.log.session_id
    await asyncio.sleep(_delay_for(session_id, getattr(args, "file_path", "")))
    return await _ORIG_WRITE(args, context)


async def _slow_edit(args: Any, context: Any) -> Any:
    session = context.session
    session_id = "" if session is None else session.log.session_id
    await asyncio.sleep(_delay_for(session_id, getattr(args, "file_path", "")))
    return await _ORIG_EDIT(args, context)


# 必须在建注册表之前替换：`file_tool_definitions()` 在装配时取模块全局。
file_tools.write_file = _slow_write
file_tools.edit_file = _slow_edit

DONE: dict[str, Any] = {"content": "完成", "finish_reason": "stop"}


def call(call_id: str, name: str, **arguments: Any) -> dict[str, Any]:
    return {"id": call_id, "name": name, "arguments": arguments}


def turn(*calls: dict[str, Any]) -> dict[str, Any]:
    return {"content": "", "finish_reason": "tool_calls", "tool_calls": list(calls)}


class ApprovingGate:
    """approval=ask 时一律批准：W1 判的是「批准过 + 撞租约」时那对事件还在不在。"""

    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> str:
        self.asked.append((tool_call_id, tool_name))
        return "APPROVED"


def registry_with_memory() -> ToolRegistry:
    return ToolRegistry(
        [*file_tool_definitions(), *bash_tool_definitions(), *memory_tool_definitions()]
    )


def env_for(
    scenario: str,
    session_id: str,
    entries: list[dict[str, Any]],
    table: WriteLeaseTable,
    *,
    parent: str | None = None,
    approval: str = "auto",
    gate: Any = None,
    with_memory: bool = False,
) -> Any:
    workspace = WS / scenario
    workspace.mkdir(parents=True, exist_ok=True)
    session_dir = SESSIONS / scenario
    session_dir.mkdir(parents=True, exist_ok=True)
    components = DEFAULT_TEST_COMPONENTS
    if with_memory:
        components = replace(
            components,
            memory=FileMemoryStore(
                project=workspace / "MEMORY.md", user=workspace / "user" / "MEMORY.md"
            ),
        )
    _, env = build_session_env(
        workspace,
        session_id,
        FixtureProvider(entries=entries),
        workspace=workspace,
        session_dir=session_dir,
        registry=registry_with_memory(),
        approval=approval,  # type: ignore[arg-type]
        approval_gate=gate,
        components=components,
    )
    return replace(
        env,
        settings=replace(env.settings, parent_session_id=parent),
        delegation=DelegationState(leases=table),
    )


def ts(value: str) -> float:
    return datetime.fromisoformat(value).timestamp()


def summarize(env: Any) -> dict[str, Any]:
    records = read_events(env.log.path)
    calls = {
        r.payload["tool_call_id"]: (r.payload["name"], ts(r.ts))
        for r in records
        if r.type == "tool/call"
    }
    results = []
    for r in records:
        if r.type != "tool/result":
            continue
        name, sent = calls.get(r.payload["tool_call_id"], ("?", ts(r.ts)))
        results.append(
            {
                "tool_call_id": r.payload["tool_call_id"],
                "tool": name,
                "outcome": r.payload["outcome"],
                "content": r.payload["content"][:160],
                "elapsed_s": round(ts(r.ts) - sent, 3),
            }
        )
    approvals = [
        {
            "kind": r.type,
            **{k: r.payload[k] for k in ("tool_call_id", "decision") if k in r.payload},
        }
        for r in records
        if r.type in {"approval/request", "approval/response"}
    ]
    ends = [r.payload["stop_reason"] for r in records if r.type == "session/end"]
    types = sorted({r.type for r in records})
    return {
        "session_id": env.log.session_id,
        "log": str(env.log.path.relative_to(HERE)),
        "results": results,
        "approvals": approvals,
        "event_types": types,
        "event_type_counts": {
            t: sum(1 for r in records if r.type == t) for t in types
        },
        "error_fence": [r.payload for r in records if r.type == "error/fence"],
        "stop_reason": ends[-1] if ends else None,
    }


async def run(env: Any, prompt: str, *, delay: float = 0.0) -> dict[str, Any]:
    if delay:
        await asyncio.sleep(delay)
    started = time.monotonic()
    await run_session_env(prompt=prompt, entry=ENTRY_RUN, env=env, cancel=asyncio.Event())
    summary = summarize(env)
    summary["wall_s"] = round(time.monotonic() - started, 3)
    return summary


def scenario_dir(name: str) -> Path:
    path = WS / name
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    session_dir = SESSIONS / name
    if session_dir.exists():
        shutil.rmtree(session_dir)
    session_dir.mkdir(parents=True)
    return path


EVIDENCE: dict[str, Any] = {}


async def u1_concurrent_same_file() -> None:
    """并发互斥 + 5 s 有界等待 + 同一步后续调用照常：持 6.5 s，后到者在 ~5 s 被拒。"""
    workspace = scenario_dir("U1")
    (workspace / "a.md").write_text("旧内容\n", encoding="utf-8")
    table = WriteLeaseTable()
    holder = env_for(
        "U1",
        "uat-u1-holder",
        [
            turn(call("h1", "read", file_path="a.md")),
            turn(call("h2", "write", file_path="a.md", content="holder\n")),
            DONE,
        ],
        table,
    )
    waiter = env_for(
        "U1",
        "uat-u1-waiter",
        [
            turn(call("w1", "read", file_path="a.md")),
            turn(call("w2", "write", file_path="a.md", content="waiter\n")),
            turn(call("w3", "write", file_path="b.md", content="后续调用\n")),
            DONE,
        ],
        table,
    )
    DELAYS[("uat-u1-holder", "a.md")] = 6.5
    holder_task = asyncio.create_task(run(holder, "先读再写 a.md"))
    await asyncio.sleep(0.3)
    waiter_summary = await run(waiter, "读后写 a.md，再写 b.md")
    holder_summary = await holder_task
    DELAYS.clear()
    EVIDENCE["U1"] = {
        "construct": "两个会话共用一张 WriteLeaseTable；holder 对 a.md 的 write 执行段注入 6.5 s",
        "holder": holder_summary,
        "waiter": waiter_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
        "file_b": (workspace / "b.md").read_text(encoding="utf-8"),
    }


async def u2a_parent_preempts_child() -> None:
    """父抢占子：子持 0.3 s，父的写不等待（远小于 5 s），子的写照常跑完。"""
    workspace = scenario_dir("U2a")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    parent_env = env_for(
        "U2a",
        "uat-u2-parent",
        [
            turn(call("p1", "read", file_path="a.md")),
            turn(call("p2", "write", file_path="a.md", content="parent\n")),
            DONE,
        ],
        table,
    )
    child_env = env_for(
        "U2a",
        "uat-u2-child",
        [
            turn(call("c1", "read", file_path="a.md")),
            turn(call("c2", "write", file_path="a.md", content="child\n")),
            DONE,
        ],
        table,
        parent="uat-u2-parent",
    )
    DELAYS[("uat-u2-child", "a.md")] = 0.3
    child_task = asyncio.create_task(run(child_env, "子先读再写 a.md"))
    await asyncio.sleep(0.15)
    parent_summary = await run(parent_env, "父先读再写 a.md")
    child_summary = await child_task
    DELAYS.clear()
    EVIDENCE["U2a"] = {
        "construct": "父子共用一张表（child.parent_session_id=父 id）；只给子的 write 注入 0.3 s",
        "parent": parent_summary,
        "child": child_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


async def u2b_child_waits_for_parent() -> None:
    """子不抢占父：父持 0.3 s，子等到释放后 OK，父恒 OK。"""
    workspace = scenario_dir("U2b")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    parent_env = env_for(
        "U2b",
        "uat-u2b-parent",
        [
            turn(call("p1", "read", file_path="a.md")),
            turn(call("p2", "write", file_path="a.md", content="parent\n")),
            DONE,
        ],
        table,
    )
    child_env = env_for(
        "U2b",
        "uat-u2b-child",
        [
            turn(call("c1", "read", file_path="a.md")),
            turn(call("c2", "write", file_path="a.md", content="child\n")),
            DONE,
        ],
        table,
        parent="uat-u2b-parent",
    )
    DELAYS[("uat-u2b-parent", "a.md")] = 0.3
    parent_task = asyncio.create_task(run(parent_env, "父先读再写 a.md"))
    await asyncio.sleep(0.1)
    child_summary = await run(child_env, "子先读再写 a.md")
    parent_summary = await parent_task
    DELAYS.clear()
    EVIDENCE["U2b"] = {
        "construct": "父先持 0.3 s（只给父注入），子 0.1 s 后到同一键",
        "parent": parent_summary,
        "child": child_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


async def u2c_siblings() -> None:
    """兄弟之间只有等待：同一父的两个子会话，后到者等前者释放。"""
    workspace = scenario_dir("U2c")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    first = env_for(
        "U2c",
        "uat-u2c-first",
        [
            turn(call("x1", "read", file_path="a.md")),
            turn(call("x2", "write", file_path="a.md", content="first\n")),
            DONE,
        ],
        table,
        parent="uat-u2c-root",
    )
    second = env_for(
        "U2c",
        "uat-u2c-second",
        [
            turn(call("y1", "read", file_path="a.md")),
            turn(call("y2", "write", file_path="a.md", content="second\n")),
            DONE,
        ],
        table,
        parent="uat-u2c-root",
    )
    DELAYS[("uat-u2c-first", "a.md")] = 0.3
    first_task = asyncio.create_task(run(first, "兄先读再写 a.md"))
    await asyncio.sleep(0.1)
    second_summary = await run(second, "弟先读再写 a.md")
    first_summary = await first_task
    DELAYS.clear()
    EVIDENCE["U2c"] = {
        "construct": "同一父下的两个子会话，共用一张表；只给兄的 write 注入 0.3 s",
        "first": first_summary,
        "second": second_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


async def u3_expiry_takeover(hold_seconds: float) -> None:
    """过期兜底可被接管：持有上限钉 1 s，排队者在 ~1 s 接管而不是睡满 5 s。"""
    workspace = scenario_dir("U3")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    holder = env_for(
        "U3",
        "uat-u3-holder",
        [
            turn(call("h1", "read", file_path="a.md")),
            turn(call("h2", "write", file_path="a.md", content="holder\n")),
            DONE,
        ],
        table,
    )
    waiter = env_for(
        "U3",
        "uat-u3-waiter",
        [
            turn(call("w1", "read", file_path="a.md")),
            turn(call("w2", "write", file_path="a.md", content="waiter\n")),
            DONE,
        ],
        table,
    )
    DELAYS[("uat-u3-holder", "a.md")] = 3.0
    original = delegation_module.LEASE_HOLD_SECONDS
    delegation_module.LEASE_HOLD_SECONDS = hold_seconds
    try:
        holder_task = asyncio.create_task(run(holder, "持租 3 s"))
        await asyncio.sleep(0.1)
        waiter_summary = await run(waiter, "等同一键")
        holder_summary = await holder_task
    finally:
        delegation_module.LEASE_HOLD_SECONDS = original
    DELAYS.clear()
    EVIDENCE["U3"] = {
        "construct": (
            f"LEASE_HOLD_SECONDS 钉 {hold_seconds} s（模块常量，脚本内临时改），"
            "holder 执行段 3 s（远超持有上限），waiter 0.1 s 后到"
        ),
        "holder": holder_summary,
        "waiter": waiter_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


async def u4_write_and_edit_same_key() -> None:
    """write 与 edit 同键：edit 必须等到那把 write 的租约释放，不是各写各的。"""
    workspace = scenario_dir("U4")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    writer = env_for(
        "U4",
        "uat-u4-writer",
        [
            turn(call("k1", "read", file_path="a.md")),
            turn(call("k2", "write", file_path="a.md", content="base\n")),
            DONE,
        ],
        table,
    )
    editor = env_for(
        "U4",
        "uat-u4-editor",
        [
            turn(call("e1", "read", file_path="a.md")),
            turn(call("e2", "edit", file_path="a.md", old_string="base", new_string="edited")),
            DONE,
        ],
        table,
    )
    DELAYS[("uat-u4-writer", "a.md")] = 0.3
    writer_task = asyncio.create_task(run(writer, "读后写 a.md"))
    await asyncio.sleep(0.15)
    editor_summary = await run(editor, "读后编辑 a.md")
    writer_summary = await writer_task
    DELAYS.clear()
    EVIDENCE["U4"] = {
        "construct": "write 持 0.3 s（只给 writer 注入）；edit 在 0.15 s 时到达同一键",
        "writer": writer_summary,
        "editor": editor_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


async def u5_bash_takes_no_lease() -> None:
    """bash 不取租（已声明缺口）：write 持租期间 bash 写同一文件不被拦。"""
    workspace = scenario_dir("U5")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    holder = env_for(
        "U5",
        "uat-u5-holder",
        [
            turn(call("h1", "read", file_path="a.md")),
            turn(call("h2", "write", file_path="a.md", content="write-wins\n")),
            DONE,
        ],
        table,
    )
    basher = env_for(
        "U5",
        "uat-u5-bash",
        [
            turn(call("b1", "bash", command="printf 'bash-write\\n' >> a.md")),
            DONE,
        ],
        table,
    )
    DELAYS[("uat-u5-holder", "a.md")] = 3.0
    holder_task = asyncio.create_task(run(holder, "持租写 a.md"))
    await asyncio.sleep(0.2)
    bash_summary = await run(basher, "bash 追加 a.md")
    holder_summary = await holder_task
    DELAYS.clear()
    EVIDENCE["U5"] = {
        "construct": "write 持租 3 s；bash 在 0.2 s 时追加同一文件",
        "holder": holder_summary,
        "basher": bash_summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


async def u6_memory_takes_no_lease() -> None:
    """记忆存储不取租：写租约在飞时 memory add 立刻返回。"""
    workspace = scenario_dir("U6")
    table = WriteLeaseTable()
    holder = env_for(
        "U6",
        "uat-u6-holder",
        [
            turn(call("h1", "write", file_path="a.md", content="holder\n")),
            DONE,
        ],
        table,
    )
    memorizer = env_for(
        "U6",
        "uat-u6-memory",
        [
            turn(
                call(
                    "m1",
                    "memory",
                    action="add",
                    scope="project",
                    content="UAT 记忆条目",
                )
            ),
            DONE,
        ],
        table,
        with_memory=True,
    )
    DELAYS[("uat-u6-holder", "a.md")] = 0.6
    holder_task = asyncio.create_task(run(holder, "持租写 a.md"))
    await asyncio.sleep(0.1)
    memory_summary = await run(memorizer, "记一条项目记忆")
    holder_summary = await holder_task
    DELAYS.clear()
    EVIDENCE["U6"] = {
        "construct": "write 持租 0.6 s；memory add 在 0.1 s 时到达",
        "holder": holder_summary,
        "memorizer": memory_summary,
        "memory_file": (workspace / "MEMORY.md").read_text(encoding="utf-8")
        if (workspace / "MEMORY.md").exists()
        else None,
    }


async def u7_approved_write_blocked_by_lease() -> None:
    """W1：批准过的写撞上租约冲突——approval request/response 仍 1:1，回合继续。"""
    workspace = scenario_dir("U7")
    (workspace / "a.md").write_text("base\n", encoding="utf-8")
    table = WriteLeaseTable()
    holder = env_for(
        "U7",
        "uat-u7-holder",
        [
            turn(call("h1", "read", file_path="a.md")),
            turn(call("h2", "write", file_path="a.md", content="holder\n")),
            DONE,
        ],
        table,
    )
    gate = ApprovingGate()
    approved = env_for(
        "U7",
        "uat-u7-approved",
        [
            turn(
                call("a1", "read", file_path="a.md"),
            ),
            turn(
                call("a2", "write", file_path="a.md", content="approved\n"),
                call("a3", "write", file_path="c.md", content="同一步后续\n"),
            ),
            DONE,
        ],
        table,
        approval="ask",
        gate=gate,
    )
    DELAYS[("uat-u7-holder", "a.md")] = 6.5
    holder_task = asyncio.create_task(run(holder, "持租写 a.md"))
    await asyncio.sleep(0.3)
    approved_summary = await run(approved, "批准后写 a.md")
    holder_summary = await holder_task
    DELAYS.clear()
    EVIDENCE["U7"] = {
        "construct": "approval=ask + 门恒批准；a.md 被另一会话持租 6.5 s",
        "asked": gate.asked,
        "holder": holder_summary,
        "approved": approved_summary,
        "file_c": (workspace / "c.md").read_text(encoding="utf-8"),
    }


async def u10_one_session_two_writes_in_one_batch() -> None:
    """补充观察（不在场次判据内）：同一会话在同一步里两次写同一文件——重入不等。

    design §3.3 写的是「持有者与请求者相同即获准（重入，不计数）」，spec 只承诺
    「两个会话之间」互斥；这一场把「同一会话内部不互斥」的实际后果记下来。
    """
    workspace = scenario_dir("U10")
    table = WriteLeaseTable()
    env = env_for(
        "U10",
        "uat-u10-solo",
        [
            turn(
                call("s1", "write", file_path="a.md", content="第一笔\n"),
                call("s2", "write", file_path="a.md", content="第二笔\n"),
            ),
            DONE,
        ],
        table,
    )
    DELAYS[("uat-u10-solo", "a.md")] = 0.2
    summary = await run(env, "同一步写两次 a.md")
    DELAYS.clear()
    EVIDENCE["U10"] = {
        "construct": "同一会话在同一步声明两次 write 到 a.md（执行段各 0.2 s），重入不互相等待",
        "session": summary,
        "file_a": (workspace / "a.md").read_text(encoding="utf-8"),
    }


def u8_host_shared_table() -> None:
    """宿主两个根会话共用一张表：真实 HostState / create_session 上验身份。"""
    from mini_harness.session.assembly import AssemblyRequest
    from mini_harness.session.host import HostSession, HostState, create_session

    workspace = scenario_dir("U8")
    fixture = workspace / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    state = HostState(
        defaults=AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            workspace=str(workspace),
            session_dir=str(SESSIONS / "U8"),
        )
    )
    first = create_session(state, state.defaults, {})
    second = create_session(state, state.defaults, {})
    assert isinstance(first, HostSession) and isinstance(second, HostSession)
    EVIDENCE["U8"] = {
        "construct": "一个 HostState 里 create_session 两次",
        "first_session": first.env.log.session_id,
        "second_session": second.env.log.session_id,
        "lease_table_is_same_object": first.env.delegation.leases
        is second.env.delegation.leases,
        "table_is_host_table": first.env.delegation.leases is state.leases,
    }


async def u9_real_endpoint_conflict() -> None:
    """真实端点：两个真模型会话共用一张表，holder 的执行段注入 6.5 s，后到者撞租约。

    真模型自己决定 read → write；唯一注入是 holder 的写时长（真模型写只有毫秒级，
    自然重叠在用户动作层不可复现——见 UAT 文档「未覆盖」）。
    """
    import os

    from mini_harness.session.assembly import AssemblyRequest, assemble

    workspace = scenario_dir("U9")
    (workspace / "notes.md").write_text("起始\n", encoding="utf-8")
    base = AssemblyRequest(
        provider="deepseek",
        model="deepseek-flash",
        proxy="http://127.0.0.1:18080",
        workspace=str(workspace),
        session_dir=str(SESSIONS / "U9"),
        sandbox="workspace-write",
        approval="auto",
        max_steps=6,
        auto_approve=True,
    )
    table = WriteLeaseTable()
    envs = []
    for _ in range(2):
        prepared = assemble(
            base,
            os.environ,
            entry=ENTRY_RUN,
            allow_danger_full_access=False,
            allow_auto_approval=True,
            write_deny_provider=None,
        )
        if not hasattr(prepared, "provider"):
            raise RuntimeError(f"装配失败：{prepared}")
        envs.append(prepared)
    # 两个会话共用一张租约表：与宿主 / subagent 的装配同形。
    holder = replace(
        SessionEnv(
            provider=envs[0].provider,
            log=envs[0].log,
            settings=envs[0].settings,
            components=envs[0].components,
        ),
        delegation=DelegationState(leases=table),
    )
    waiter = replace(
        SessionEnv(
            provider=envs[1].provider,
            log=envs[1].log,
            settings=envs[1].settings,
            components=envs[1].components,
        ),
        delegation=DelegationState(leases=table),
    )

    prompt = "先 read notes.md，再 write 覆盖它：内容原样保留并在末尾加一行 {tag}。只做这两步，做完用一句话说明。"
    DELAYS[(holder.log.session_id, "notes.md")] = 6.5
    holder_task = asyncio.create_task(run(holder, prompt.format(tag="holder行")))
    await asyncio.sleep(1.5)
    waiter_summary = await run(waiter, prompt.format(tag="waiter行"))
    holder_summary = await holder_task
    DELAYS.clear()
    EVIDENCE["U9"] = {
        "construct": (
            "真实端点 deepseek/deepseek-flash（显式代理 127.0.0.1:18080）；两个会话共用一张表；"
            "holder 的 write 执行段注入 6.5 s，waiter 1.5 s 后开始（真模型自己决定 read→write）"
        ),
        "holder": holder_summary,
        "waiter": waiter_summary,
        "file_notes": (workspace / "notes.md").read_text(encoding="utf-8"),
    }


async def main() -> None:
    for path in (SESSIONS, WS):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
    u8_host_shared_table()
    await u1_concurrent_same_file()
    await u2a_parent_preempts_child()
    await u2b_child_waits_for_parent()
    await u2c_siblings()
    await u3_expiry_takeover(1.0)
    await u4_write_and_edit_same_key()
    await u5_bash_takes_no_lease()
    await u6_memory_takes_no_lease()
    await u7_approved_write_blocked_by_lease()
    await u10_one_session_two_writes_in_one_batch()
    (HERE / "evidence.json").write_text(
        json.dumps(EVIDENCE, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if "--real" in sys.argv:
        await u9_real_endpoint_conflict()
        (HERE / "evidence-real.json").write_text(
            json.dumps({"U9": EVIDENCE["U9"]}, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(EVIDENCE, ensure_ascii=False, indent=2))



if __name__ == "__main__":
    asyncio.run(main())
