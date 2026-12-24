"""假 OpenAI 兼容端点：记录请求体、按剧本回包、可选严格校验工具配对。

只用于本次只读复现，不进仓库。
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCENARIO = "bash_hang"
OUT = "/tmp/fake-requests.jsonl"
DELAY = 3.0
COUNT = 0
LOCK = threading.Lock()


def validate(messages: list[dict]) -> list[str]:
    errors: list[str] = []
    pending: list[str] = []
    for index, message in enumerate(messages):
        role = message.get("role")
        if role == "assistant":
            calls = message.get("tool_calls") or []
            if pending:
                errors.append(
                    f"msg[{index}] assistant 出现前仍有未配对的 tool_calls {pending}"
                )
                pending = []
            for call in calls:
                pending.append(str(call.get("id")))
        elif role == "tool":
            call_id = message.get("tool_call_id")
            if call_id in pending:
                pending.remove(call_id)
            else:
                errors.append(
                    f"msg[{index}] tool 结果 tool_call_id={call_id!r} 找不到对应的 assistant tool_call"
                )
        else:
            if pending:
                errors.append(
                    f"msg[{index}] role={role} 之前仍有未配对的 tool_calls {pending}"
                )
                pending = []
    if pending:
        errors.append(f"请求体结尾仍有未配对的 tool_calls {pending}")
    return errors


def _chunk(payload: dict) -> bytes:
    return ("data: " + json.dumps(payload, ensure_ascii=False) + "\n\n").encode()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args: object) -> None:  # 静音
        return

    def do_POST(self) -> None:  # noqa: N802
        global COUNT
        length = int(self.headers.get("content-length", "0"))
        raw = self.rfile.read(length)
        body = json.loads(raw)
        with LOCK:
            COUNT += 1
            sequence = COUNT
        messages = body.get("messages", [])
        errors = validate(messages)
        record = {
            "n": sequence,
            "stream": bool(body.get("stream")),
            "errors": errors,
            "roles": [
                {
                    "role": m.get("role"),
                    "tool_calls": [c.get("id") for c in (m.get("tool_calls") or [])],
                    "tool_call_id": m.get("tool_call_id"),
                    "content_head": (m.get("content") or "")[:40],
                }
                for m in messages
            ],
            "body": body,
        }
        with open(OUT, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        if errors:
            payload = json.dumps(
                {"error": {"message": "工具消息未配对：" + "; ".join(errors), "type": "invalid_request_error"}},
                ensure_ascii=False,
            ).encode()
            self.send_response(400)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        self._respond(sequence, body)

    def _respond(self, sequence: int, body: dict) -> None:
        stream = bool(body.get("stream"))
        if SCENARIO in {"slow_stream", "slow_nonstream", "slow_bash"}:
            time.sleep(DELAY)
        if SCENARIO == "always_400":
            payload = json.dumps(
                {"error": {"message": "msg[3]: assistant content 不能为空", "type": "invalid_request_error"}},
                ensure_ascii=False,
            ).encode()
            self.send_response(400)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if SCENARIO == "reasoning_slow" and sequence == 1 and stream:
            self._stream_reasoning_then_stall()
            return
        if sequence == 1 and SCENARIO in {"bash_hang", "bash_term_ignored", "slow_stream", "slow_bash", "bash_truncate", "bash_detach"}:
            if SCENARIO == "bash_truncate":
                command = "printf '半截' > notes.txt; sleep 30"
            elif SCENARIO == "bash_detach":
                command = (
                    "setsid sh -c 'i=0; while [ $i -lt 150 ]; do echo x >> leaked.txt;"
                    " sleep 0.2; i=$((i+1)); done' & sleep 30"
                )
            elif SCENARIO == "bash_term_ignored":
                command = (
                    "python -c \"import signal,time,pathlib;"
                    "signal.signal(signal.SIGTERM, signal.SIG_IGN);"
                    "p=pathlib.Path('tick.txt');"
                    "[ (p.open('a').write('x'), time.sleep(0.2))[1] for _ in range(300)]\""
                )
            else:
                command = (
                    "python -c \"import time,pathlib;"
                    "p=pathlib.Path('tick.txt');"
                    "[ (p.open('a').write('x'), time.sleep(0.2))[1] for _ in range(300)]\""
                )
            call = {
                "id": "call_1",
                "type": "function",
                "function": {"name": "bash", "arguments": json.dumps({"command": command, "timeout_seconds": 60})},
            }
            if stream:
                self._stream_tool_call(call)
            else:
                self._json(
                    {
                        "id": "chatcmpl-1",
                        "object": "chat.completion",
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": "", "tool_calls": [call]},
                                "finish_reason": "tool_calls",
                            }
                        ],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                    }
                )
            return
        text = f"第{sequence}次请求的回复"
        if stream:
            self._stream_text(text)
        else:
            self._json(
                {
                    "id": f"chatcmpl-{sequence}",
                    "object": "chat.completion",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": text},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                }
            )

    def _json(self, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _stream_reasoning_then_stall(self) -> None:
        self._start_sse()
        for piece in ("让我想想", "这件事"):
            self.wfile.write(
                _chunk(
                    {
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"reasoning_content": piece},
                                "finish_reason": None,
                            }
                        ]
                    }
                )
            )
            self.wfile.flush()
            time.sleep(0.05)
        time.sleep(3.0)
        self.wfile.write(
            _chunk({"choices": [{"index": 0, "delta": {"content": "想完了"}, "finish_reason": None}]})
        )
        self.wfile.write(_chunk({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def _start_sse(self) -> None:
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.send_header("connection", "close")
        self.end_headers()

    def _stream_text(self, text: str) -> None:
        self._start_sse()
        for piece in (text[:3], text[3:]):
            self.wfile.write(
                _chunk({"choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}]})
            )
            self.wfile.flush()
            time.sleep(0.05)
        self.wfile.write(_chunk({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}))
        self.wfile.write(
            _chunk({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})
        )
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def _stream_tool_call(self, call: dict) -> None:
        self._start_sse()
        head = {
            "choices": [
                {
                    "index": 0,
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": call["id"],
                                "type": "function",
                                "function": {
                                    "name": "bash",
                                    "arguments": call["function"]["arguments"][:20],
                                },
                            }
                        ]
                    },
                    "finish_reason": None,
                }
            ]
        }
        tail = {
            "choices": [
                {
                    "index": 0,
                    "delta": {
                        "tool_calls": [
                            {"index": 0, "function": {"arguments": call["function"]["arguments"][20:]}}
                        ]
                    },
                    "finish_reason": None,
                }
            ]
        }
        for payload in (head, tail):
            self.wfile.write(_chunk(payload))
            self.wfile.flush()
            time.sleep(0.05)
        self.wfile.write(_chunk({"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def main() -> None:
    global SCENARIO, OUT, DELAY
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--scenario", default="bash_hang")
    parser.add_argument("--out", default="/tmp/fake-requests.jsonl")
    parser.add_argument("--delay", type=float, default=3.0)
    args = parser.parse_args()
    SCENARIO, OUT, DELAY = args.scenario, args.out, args.delay
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
