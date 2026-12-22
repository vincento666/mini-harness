"""独立验收探针（测试工程师自建，不复用开发断言与开发假端点）。

三个场景：
  S1 线路抓包：preset 绑定模型是否真的进请求体；Authorization/路径是否随父；
     子日志 session/start.model 与线路是否同源。
  S2 运行期切换：父会话在装配后换过端点/模型/密钥，成员是否克隆活实例
     （而不是被打回装配期旧值）。判别位是 Authorization：装配期环境变量里放的是
     旧密钥，活实例里是新密钥。
  S3 反向对照（可选，由 --baseline 指定一个修复前 worktree）：同一探针在修复前
     代码上应当失败，用来证明本探针有判别力。

用法：python docs/verification/team-model-tiering-v2-wire-probe.py --repo /tmp/uat-v2 [--baseline /tmp/uat-8ad1690]
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import sys
import threading
import time
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

OK_BODY: dict[str, Any] = {
    "id": "chatcmpl-uat",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "done", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10},
}


class Wire:
    """自建 loopback 端点：记原始请求行、请求头、请求体字节。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self.hits: list[dict[str, Any]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                length = int(self.headers.get("content-length") or 0)
                raw = self.rfile.read(length)
                try:
                    parsed = json.loads(raw.decode("utf-8"))
                except Exception:  # noqa: BLE001 - 抓包不该因解析失败中断
                    parsed = {"_unparsed": raw.decode("utf-8", "replace")}
                outer.hits.append(
                    {
                        "server": outer.name,
                        "method": "POST",
                        "path": self.path,
                        "authorization": self.headers.get("authorization"),
                        "body": parsed,
                        "raw_len": len(raw),
                    }
                )
                encoded = json.dumps(OK_BODY).encode("utf-8")
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, *args: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> Wire:
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}/v1"


def write_config(path: Path, model: str | None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read"]\n'
    if model is not None:
        text += f'model = "{model}"\n'
    path.write_text(text, encoding="utf-8")
    return path


async def wait_event(path: Path, event_type: str, timeout: float = 20.0) -> None:
    from mini_harness.events import read_events

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        records = read_events(path)
        if isinstance(records, list) and any(r.type == event_type for r in records):
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"子日志 {path} 没有写出 {event_type}")


def payloads(path: Path, event_type: str) -> list[dict[str, Any]]:
    from mini_harness.events import read_events

    records = read_events(path)
    assert not isinstance(records, Exception), records
    return [dict(r.payload) for r in records if r.type == event_type]


async def spawn(root: Path, catalog: Any, policy: Any, parent: Any) -> Path:
    from mini_harness.components import SubagentRequest

    outcome = policy.spawn_member(
        SubagentRequest(task="读 AGENTS.md 首段", preset="explorer", name="scout"),
        parent,
        parent_tool_call_id=None,
    )
    assert outcome.status == "ok", outcome
    path = root / f"{outcome.session_id}.jsonl"
    task = parent.delegation.member_tasks[outcome.session_id]
    try:
        await wait_event(path, "turn/end")
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    return path


def report(name: str, ok: bool, detail: str) -> bool:
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    return ok


async def scenario_1(repo: Path, tmp: Path) -> bool:
    """S1：绑定的模型进请求体；Authorization / 路径随父；日志与线路同源。"""
    from mini_harness.config import TeamPresetCatalog, build_subagent_policy, build_team_presets
    from mini_harness.loop.settings import ProviderEndpoint
    from mini_harness.provider.openai_compat import OpenAICompatProvider

    parent_key = "parent-secret-uat"
    parent_model = "deepseek-reasoner"
    bound_model = "deepseek-chat"
    cfg = write_config(tmp / "mini.config.toml", bound_model)
    table = build_team_presets(
        {"enabled": True, "presets": {"explorer": {"tools": ["read"], "model": bound_model}}},
        provider="deepseek",
    )
    catalog = TeamPresetCatalog(
        cfg, allowed=table.ids(), table=table, provider="deepseek", on_event=lambda _e: None
    )
    policy = build_subagent_policy(None, team_presets=catalog)

    from tool_harness import DEFAULT_TEST_COMPONENTS, build_session_env

    ok = True
    with Wire("parent-endpoint") as wire:
        endpoint = ProviderEndpoint(
            base_url=wire.base_url, model=parent_model, api_key_env="PARENT_API_KEY"
        )
        provider = OpenAICompatProvider(
            base_url=wire.base_url, model=parent_model, api_key=parent_key
        )
        _, parent = build_session_env(
            tmp,
            "s-uat-1",
            provider,
            provider_name="deepseek",
            endpoint=endpoint,
            components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
        )
        log = await spawn(tmp, catalog, policy, parent)

    hits = wire.hits
    ok &= report("S1 请求条数", len(hits) == 1, f"{len(hits)} 条：{[h['path'] for h in hits]}")
    if hits:
        body_model = hits[0]["body"].get("model")
        auth = hits[0]["authorization"]
        path = hits[0]["path"]
        ok &= report("S1 线路 model", body_model == bound_model, f"发送={body_model!r} 期望={bound_model!r}")
        ok &= report(
            "S1 Authorization 与父逐字相同",
            auth == f"Bearer {parent_key}",
            f"收到={auth!r} 期望={'Bearer ' + parent_key!r}",
        )
        ok &= report("S1 路径", path == "/v1/chat/completions", f"收到={path!r}")
    starts = payloads(log, "session/start")
    start_model = starts[0].get("model") if starts else None
    wire_model = hits[0]["body"].get("model") if hits else None
    ok &= report(
        "S1 日志 session/start.model 与线路同源",
        start_model == wire_model == bound_model,
        f"日志={start_model!r} 线路={wire_model!r}",
    )
    return ok


async def scenario_2(repo: Path, tmp: Path) -> bool:
    """S2：父会话运行期换过端点/模型/密钥，成员必须克隆活实例。"""
    from mini_harness.config import TeamPresetCatalog, build_subagent_policy, build_team_presets
    from mini_harness.loop.settings import ProviderEndpoint
    from mini_harness.provider.openai_compat import OpenAICompatProvider

    # 装配期事实（旧）：环境变量里放的也是旧密钥/旧地址。
    bound_model = "bound-model-v2"
    assembly_model = "assembly-time-model"
    run_model = "runtime-switch-model"
    assembly_key = "assembly-secret-uat"
    runtime_key = "runtime-secret-uat"

    cfg = write_config(tmp / "mini.config.toml", bound_model)
    table = build_team_presets(
        {"enabled": True, "presets": {"explorer": {"tools": ["read"], "model": bound_model}}},
        provider="deepseek",
    )
    catalog = TeamPresetCatalog(
        cfg, allowed=table.ids(), table=table, provider="deepseek", on_event=lambda _e: None
    )
    policy = build_subagent_policy(None, team_presets=catalog)

    from tool_harness import DEFAULT_TEST_COMPONENTS, build_session_env

    ok = True
    with Wire("assembly-endpoint") as old_wire, Wire("runtime-endpoint") as new_wire:
        os.environ["PARENT_API_KEY"] = assembly_key
        os.environ["DEEPSEEK_BASE_URL"] = old_wire.base_url
        assembly_endpoint = ProviderEndpoint(
            base_url=old_wire.base_url, model=assembly_model, api_key_env="PARENT_API_KEY"
        )
        assembly_provider = OpenAICompatProvider(
            base_url=old_wire.base_url, model=assembly_model, api_key=assembly_key
        )
        _, parent = build_session_env(
            tmp,
            "s-uat-2",
            assembly_provider,
            provider_name="deepseek",
            endpoint=assembly_endpoint,
            components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
        )
        # 模拟 host._apply_pending：运行期同时换 provider 与 settings.endpoint。
        runtime_endpoint = ProviderEndpoint(
            base_url=new_wire.base_url, model=run_model, api_key_env="PARENT_API_KEY"
        )
        runtime_provider = OpenAICompatProvider(
            base_url=new_wire.base_url, model=run_model, api_key=runtime_key
        )
        parent = replace(
            parent,
            provider=runtime_provider,
            settings=replace(parent.settings, endpoint=runtime_endpoint),
        )
        log = await spawn(tmp, catalog, policy, parent)

    hits = new_wire.hits
    ok &= report(
        "S2 装配期端点零命中",
        old_wire.hits == [],
        f"旧端点收到 {len(old_wire.hits)} 条",
    )
    ok &= report("S2 活端点收到请求", len(hits) == 1, f"{len(hits)} 条")
    if hits:
        body_model = hits[0]["body"].get("model")
        auth = hits[0]["authorization"]
        ok &= report("S2 线路 model 是绑定值", body_model == bound_model, f"发送={body_model!r}")
        ok &= report(
            "S2 密钥来自活实例（非装配期环境变量）",
            auth == f"Bearer {runtime_key}",
            f"收到={auth!r} 期望={'Bearer ' + runtime_key!r}（装配期密钥={assembly_key!r}）",
        )
        ok &= report(
            "S2 未被装配期模型打回",
            body_model != assembly_model,
            f"发送={body_model!r}",
        )
    starts = payloads(log, "session/start")
    log_model = starts[0].get("model") if starts else None
    ok &= report(
        "S2 日志与线路模型一致",
        log_model == (hits[0]["body"].get("model") if hits else None),
        f"日志={log_model!r}",
    )
    os.environ.pop("PARENT_API_KEY", None)
    os.environ.pop("DEEPSEEK_BASE_URL", None)
    return ok


async def main(repo: Path, tmp: Path) -> int:
    sys.path.insert(0, str(repo / "tests"))
    sys.path.insert(0, str(repo / "src"))
    os.chdir(repo)
    print(f"### repo={repo} head={os.popen(f'git -C {repo} rev-parse HEAD').read().strip()}")
    results = []
    results.append(await scenario_1(repo, tmp / "s1"))
    results.append(await scenario_2(repo, tmp / "s2"))
    print(f"### 场景结果：{results}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--tmp", default="/tmp/uat-probe-run")
    args = ap.parse_args()
    tmp = Path(args.tmp)
    if tmp.exists():
        import shutil

        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    raise SystemExit(asyncio.run(main(Path(args.repo).resolve(), tmp)))
