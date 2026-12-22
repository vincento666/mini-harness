"""UAT 拦截器：OpenAI 兼容的假端点，记录每个请求的 (URL, 认证头, model, tools 键名)。

不是产品代码，只用于独立验收：证明派生成员「只换 endpoint.model」。
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

LOCK = threading.Lock()
SEQ = 0
PARENT_CALLS = 0
LOG_PATH = "/tmp/uat-work/fake-llm.jsonl"

MARK_EXPLORER = "CHILD-EXPLORER"
MARK_REVIEWER = "CHILD-REVIEWER"

# 父会话（Lead）按调用序号拿动作；成员一律回一句文本。
PARENT_SCRIPT: list[dict[str, Any]] = [
    {
        "tool_calls": [
            {
                "id": "call_spawn_scout",
                "name": "team_spawn",
                "arguments": {
                    "name": "scout",
                    "preset": "explorer",
                    "task": f"{MARK_EXPLORER} 读一句话并复述",
                },
            },
            {
                "id": "call_spawn_critic",
                "name": "team_spawn",
                "arguments": {
                    "name": "critic",
                    "preset": "reviewer",
                    "task": f"{MARK_REVIEWER} 读一句话并复述",
                },
            },
        ]
    },
    {"text": "第一轮完成：两个成员已派出。"},
    {
        "tool_calls": [
            {
                "id": "call_send_scout",
                "name": "send_message",
                "arguments": {"to": "scout", "content": f"{MARK_EXPLORER} 再确认一次当前模型"},
            }
        ]
    },
    {"text": "已唤醒 scout。"},
    {
        "tool_calls": [
            {
                "id": "call_spawn_scout2",
                "name": "team_spawn",
                "arguments": {
                    "name": "scout2",
                    "preset": "explorer",
                    "task": f"{MARK_EXPLORER} 第二轮派生",
                },
            }
        ]
    },
    {"text": "已派第二轮 explorer。"},
]


def _first_user(messages: Any) -> str:
    if not isinstance(messages, list):
        return ""
    for message in messages:
        if isinstance(message, dict) and message.get("role") == "user":
            content = message.get("content")
            if isinstance(content, str):
                return content
    return ""


def _classify(messages: Any) -> str:
    text = _first_user(messages)
    if MARK_EXPLORER in text:
        return "child-explorer"
    if MARK_REVIEWER in text:
        return "child-reviewer"
    return "parent"


def _schema_keys(schema: Any, found: set[str]) -> set[str]:
    """递归收集 schema 里出现的键名（只为查 model / tier / auto）。"""
    if isinstance(schema, dict):
        for key, value in schema.items():
            found.add(key)
            _schema_keys(value, found)
    elif isinstance(schema, list):
        for item in schema:
            _schema_keys(item, found)
    return found


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args: Any) -> None:  # 静音：记录由我们写
        return

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(length)
        body = json.loads(raw.decode("utf-8"))
        global SEQ, PARENT_CALLS
        with LOCK:
            SEQ += 1
            seq = SEQ
            kind = _classify(body.get("messages"))
            if kind == "parent":
                PARENT_CALLS += 1
                action = PARENT_SCRIPT[min(PARENT_CALLS, len(PARENT_SCRIPT)) - 1]
            else:
                # 把「实际服务这个请求的 model」回给客户端：日志里的正文就能对上线上模型。
                action = {"text": f"SERVED-BY:{body.get('model')}"}
            token = self.headers.get("authorization") or ""
            tools = body.get("tools") or []
            keys = _schema_keys(tools, set())
            record = {
                "seq": seq,
                "server_url": f"http://{self.headers.get('host')}{self.path}",
                "path": self.path,
                "kind": kind,
                "model": body.get("model"),
                "stream": body.get("stream"),
                "authorization_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
                "authorization_present": bool(token),
                "tool_names": sorted(
                    tool.get("function", {}).get("name", "?")
                    for tool in tools
                    if isinstance(tool, dict)
                ),
                "tool_schema_model_keys": sorted(keys & {"model", "tier", "auto"}),
                "first_user": _first_user(body.get("messages"))[:120],
                "action": "tool_calls" if "tool_calls" in action else "text",
            }
            with open(LOG_PATH, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            if kind == "parent" and PARENT_CALLS == 1:
                with open("/tmp/uat-work/wire-tools-parent.json", "w", encoding="utf-8") as handle:
                    json.dump(tools, handle, ensure_ascii=False, indent=2)
            dump_dir = __import__("pathlib").Path("/tmp/uat-work/wire")
            dump_dir.mkdir(parents=True, exist_ok=True)
            with open(dump_dir / f"req-{seq:02d}.json", "w", encoding="utf-8") as handle:
                json.dump(
                    {"kind": kind, "headers": dict(self.headers), "body": body},
                    handle,
                    ensure_ascii=False,
                    indent=2,
                )

        if not body.get("stream"):
            payload = self._non_stream(action)
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.send_header("transfer-encoding", "chunked")
        self.end_headers()
        for chunk in self._stream_chunks(action):
            self._write_chunk(chunk)
        self._write_chunk("data: [DONE]\n\n")
        self.wfile.write(b"0\r\n\r\n")
        self.wfile.flush()

    def _write_chunk(self, text: str) -> None:
        data = text.encode("utf-8")
        self.wfile.write(f"{len(data):x}\r\n".encode("ascii"))
        self.wfile.write(data)
        self.wfile.write(b"\r\n")
        self.wfile.flush()

    def _non_stream(self, action: dict[str, Any]) -> dict[str, Any]:
        if "text" in action:
            message = {"role": "assistant", "content": action["text"]}
            finish = "stop"
        else:
            message = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["arguments"], ensure_ascii=False),
                        },
                    }
                    for call in action["tool_calls"]
                ],
            }
            finish = "tool_calls"
        return {
            "id": "chatcmpl-uat",
            "object": "chat.completion",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }

    def _stream_chunks(self, action: dict[str, Any]) -> list[str]:
        chunks: list[str] = []
        if "text" in action:
            chunks.append(
                json.dumps(
                    {
                        "choices": [
                            {"index": 0, "delta": {"content": action["text"]}, "finish_reason": None}
                        ]
                    },
                    ensure_ascii=False,
                )
            )
            finish = "stop"
        else:
            for index, call in enumerate(action["tool_calls"]):
                chunks.append(
                    json.dumps(
                        {
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {
                                        "tool_calls": [
                                            {
                                                "index": index,
                                                "id": call["id"],
                                                "type": "function",
                                                "function": {
                                                    "name": call["name"],
                                                    "arguments": json.dumps(
                                                        call["arguments"], ensure_ascii=False
                                                    ),
                                                },
                                            }
                                        ]
                                    },
                                    "finish_reason": None,
                                }
                            ]
                        },
                        ensure_ascii=False,
                    )
                )
            finish = "tool_calls"
        chunks.append(
            json.dumps({"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]})
        )
        chunks.append(
            json.dumps(
                {
                    "choices": [],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                }
            )
        )
        return [f"data: {chunk}\n\n" for chunk in chunks]


def main() -> None:
    port = int(sys.argv[1])
    global LOG_PATH, PARENT_SCRIPT
    if len(sys.argv) > 2:
        LOG_PATH = sys.argv[2]
    if __import__("os").environ.get("UAT_MODE") == "unknown-preset":
        PARENT_SCRIPT = [
            {
                "tool_calls": [
                    {
                        "id": "call_spawn_ghost",
                        "name": "team_spawn",
                        "arguments": {"name": "ghost", "preset": "ghost", "task": f"{MARK_EXPLORER} 幽灵档"},
                    }
                ]
            },
            {"text": "已尝试幽灵档。"},
        ]
    open(LOG_PATH, "w", encoding="utf-8").close()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"fake-llm listening on 127.0.0.1:{port} log={LOG_PATH}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
