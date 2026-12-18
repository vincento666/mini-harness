#!/usr/bin/env python3
"""真实端点验证：远端模型列表 + 宿主会话回一圈。

用法（宿主已经起来、`MINIHNS_HOST_TOKEN` 在环境里）：

    python scripts/real-endpoint-verify.py \
        --host-url http://127.0.0.1:19410 \
        --provider deepseek \
        --base-url https://api.deepseek.com \
        --token-env DEEPSEEK_API_KEY \
        --model deepseek-chat \
        --evidence-out /tmp/real-endpoint-evidence.json

判据：
1. 远端 `<base-url>/models` 真返回非空列表，证据里 `source: remote`（不是本地预设回退）；
2. `POST /sessions` 能建会话，`POST /sessions/<id>/messages` 能被接受；
3. 事件回放里出现非空 `model/response`，且没有 `error/model`，`turn/end` 在超时前到达。

密钥只从 `--token-env` 指定的环境变量读，不打印、不写盘；所有错误信息都会把密钥替换成
`***` 再输出。退出码：0 通过；1 断言失败；2 参数或环境错误。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REQUEST_TIMEOUT_SECONDS = 30.0
TURN_TIMEOUT_SECONDS = 180.0
POLL_SECONDS = 2.0
PROMPT = "只回复两个字：可用"

# 自动挑模型时的优先级：OpenAI 的 `/models` 会把 embedding / 音频等非对话模型也列出来。
PREFERRED_MODEL_FRAGMENTS = ("gpt-4o", "gpt-4.1", "gpt-4", "gpt-3.5-turbo", "o3", "o4")
NON_CHAT_FRAGMENTS = (
    "embed",
    "whisper",
    "tts",
    "dall-e",
    "moderation",
    "audio",
    "image",
    "realtime",
    "transcribe",
    "sora",
)


class VerifyFailure(Exception):
    """一条可读的断言失败；调用方负责打码后输出。"""


def _redact(text: str, token: str) -> str:
    return text.replace(token, "***") if token else text


def _request_json(
    url: str,
    token: str,
    *,
    method: str = "GET",
    body: object | None = None,
    expected: tuple[int, ...] = (200,),
) -> object:
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            status = response.status
            raw = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read()[:500].decode("utf-8", "replace")
        raise VerifyFailure(f"{method} {url} → HTTP {error.code}：{detail}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise VerifyFailure(f"{method} {url} 失败：{error}") from error
    if status not in expected:
        raise VerifyFailure(f"{method} {url} → HTTP {status}，期望 {expected}")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise VerifyFailure(f"{method} {url} 的响应不是 JSON") from error


def _remote_models(base_url: str, token: str) -> list[str]:
    """从远端 `/models` 取列表；空列表或没有 id 都是失败。"""
    payload = _request_json(f"{base_url.rstrip('/')}/models", token)
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list) or not data:
        raise VerifyFailure("远端 /models 的 data 不是非空数组")
    models = [
        item["id"]
        for item in data
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
    ]
    if not models:
        raise VerifyFailure("远端 /models 里没有一个带字符串 id 的模型")
    return models


def _pick_model(models: list[str]) -> str:
    for fragment in PREFERRED_MODEL_FRAGMENTS:
        for model in models:
            if fragment in model.lower():
                return model
    for model in models:
        if not any(fragment in model.lower() for fragment in NON_CHAT_FRAGMENTS):
            return model
    return models[0]


def _create_session(
    host: str, token: str, provider: str, model: str, base_url: str, key_env: str
) -> str:
    payload = _request_json(
        f"{host}/sessions",
        token,
        method="POST",
        body={
            "provider": provider,
            "model": model,
            "base_url": base_url,
            "api_key_env": key_env,
        },
        expected=(201,),
    )
    session_id = payload.get("session_id") if isinstance(payload, dict) else None
    if not isinstance(session_id, str) or not session_id:
        raise VerifyFailure("POST /sessions 的响应里没有 session_id")
    return session_id


def _post_message(host: str, token: str, session_id: str) -> None:
    _request_json(
        f"{host}/sessions/{session_id}/messages",
        token,
        method="POST",
        body={"content": PROMPT},
        expected=(202,),
    )


def _read_history(host: str, token: str, session_id: str) -> list[dict[str, object]]:
    """读一次只读回放（SSE），返回当前已落盘的 durable 记录。"""
    url = f"{host}/sessions/{session_id}/history/events?from=0"
    request = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {token}", "Accept": "text/event-stream"}
    )
    records: list[dict[str, object]] = []
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            for raw in response:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if not line.startswith("data: "):
                    continue
                try:
                    record = json.loads(line[len("data: ") :])
                except json.JSONDecodeError:
                    continue
                if isinstance(record, dict):
                    records.append(record)
    except urllib.error.HTTPError as error:
        raise VerifyFailure(f"GET {url} → HTTP {error.code}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise VerifyFailure(f"GET {url} 失败：{error}") from error
    return records


def _response_text(payload: object) -> str:
    if not isinstance(payload, dict):
        return ""
    blocks = payload.get("blocks")
    if isinstance(blocks, list):
        return "".join(
            block.get("text", "")
            for block in blocks
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        )
    content = payload.get("content")
    return content if isinstance(content, str) else ""


def _wait_for_turn(host: str, token: str, session_id: str) -> str:
    deadline = time.monotonic() + TURN_TIMEOUT_SECONDS
    response: object | None = None
    ended = False
    while time.monotonic() < deadline:
        for record in _read_history(host, token, session_id):
            kind = record.get("type")
            payload = record.get("payload")
            if kind == "error/model":
                code = payload.get("code") if isinstance(payload, dict) else None
                raise VerifyFailure(f"会话写了 error/model（code={code}）")
            if kind == "model/response":
                response = payload
            elif kind == "turn/end":
                ended = True
        if ended:
            break
        time.sleep(POLL_SECONDS)
    if not ended:
        raise VerifyFailure(f"{TURN_TIMEOUT_SECONDS:.0f}s 内没有等到 turn/end")
    text = _response_text(response).strip()
    if not text:
        raise VerifyFailure("model/response 的正文为空")
    return text


def _write_evidence(path: str, evidence: dict[str, object]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="真实端点验证（远端模型列表 + 宿主会话）")
    parser.add_argument("--host-url", required=True)
    parser.add_argument("--provider", required=True, choices=("openai", "deepseek", "openrouter"))
    parser.add_argument("--base-url", required=True)
    parser.add_argument(
        "--token-env", required=True, help="密钥所在环境变量名，例如 DEEPSEEK_API_KEY"
    )
    parser.add_argument(
        "--host-token-env",
        default="MINIHNS_HOST_TOKEN",
        help="宿主 Bearer token 的环境变量名（默认 MINIHNS_HOST_TOKEN，与 provider 密钥不同）",
    )
    parser.add_argument("--model", default=None, help="不传时从远端模型列表里挑一个对话模型")
    parser.add_argument("--evidence-out", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    token = os.environ.get(args.token_env, "")
    if not token:
        sys.stderr.write(f"CONFIG_ERROR: 环境变量 {args.token_env} 为空\n")
        return 2
    host_token = os.environ.get(args.host_token_env, "")
    if not host_token:
        sys.stderr.write(f"CONFIG_ERROR: 环境变量 {args.host_token_env} 为空\n")
        return 2
    host = args.host_url.rstrip("/")
    try:
        models = _remote_models(args.base_url, token)
        model = args.model or _pick_model(models)
        session_id = _create_session(
            host, host_token, args.provider, model, args.base_url, args.token_env
        )
        _post_message(host, host_token, session_id)
        text = _wait_for_turn(host, host_token, session_id)
    except VerifyFailure as error:
        message = _redact(str(error), token)
        sys.stderr.write(f"REAL_ENDPOINT_FAILED: {_redact(message, host_token)}\n")
        return 1
    evidence: dict[str, object] = {
        "source": "remote",
        "provider": args.provider,
        "base_url": args.base_url,
        "key_env": args.token_env,
        "model": model,
        "model_count": len(models),
        "models_sample": models[:20],
        "session_id": session_id,
        "response": text[:200],
    }
    # 形状断言：`source` 只有「这张表来自刚刚的远端响应」这一种合法值；将来若加本地预设回退，
    # 这里会先红，而不是把预设置成 remote 混过去。
    if evidence["source"] != "remote" or not isinstance(evidence["model_count"], int):
        sys.stderr.write("REAL_ENDPOINT_FAILED: 证据形状不合法（source/model_count）\n")
        return 1
    _write_evidence(args.evidence_out, evidence)
    print(
        "真实端点验证通过："
        f"source=remote provider={args.provider} model={model} "
        f"models={len(models)} session={session_id[:8]} response={text[:80]!r}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
