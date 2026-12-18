"""验收侧独立构造的合成会话日志（不依赖仓库任何代码）。

每个会话都是 schema_version 2 的事件流，字段照 docs 里的事件词表手写。
"""
import json
import pathlib

OUT = pathlib.Path("/tmp/verify/synth/sessions")
OUT.mkdir(parents=True, exist_ok=True)


class Log:
    def __init__(self, sid: str):
        self.sid = sid
        self.seq = 0
        self.rows: list[dict] = []

    def add(self, typ: str, ts: str, payload: dict) -> None:
        self.rows.append(
            {
                "schema_version": 2,
                "type": typ,
                "session_id": self.sid,
                "seq": self.seq,
                "ts": ts,
                "payload": payload,
            }
        )
        self.seq += 1

    def start(self, ts: str = "2026-12-10T00:00:00Z") -> None:
        self.add(
            "session/start",
            ts,
            {
                "entry": "chat",
                "workspace": "/tmp/verify/synth/ws-missing",
                "provider": "mock",
                "model": "mock",
                "window": 128000,
                "reserve": 8192,
                "sandbox": "workspace-write",
                "approval": "ask",
                "tools": [],
                "goal_policy": "v2",
            },
        )

    def user(self, ts: str, text: str) -> None:
        self.add("user/message", ts, {"blocks": [{"type": "text", "text": text}], "source": "user"})

    def turn(self, ts: str, tid: str) -> None:
        self.add("turn/start", ts, {"turn_id": tid})

    def turn_end(self, ts: str, steps: int = 1) -> None:
        self.add("turn/end", ts, {"steps": steps, "tool_calls": 0})

    def step(self, ts: str, sid: str) -> None:
        self.add("step/start", ts, {"step_id": sid})

    def request(self, ts: str, sid: str) -> None:
        self.add("model/request", ts, {"step_id": sid})

    def chunk(self, ts: str, sid: str, kind: str, text: str | None = None) -> None:
        payload: dict = {"step_id": sid, "block_index": 0, "type": kind}
        if kind == "block-start":
            payload["kind"] = "text"
        if text is not None:
            payload["text"] = text
        self.add("assistant/chunk", ts, payload)

    def response(self, ts: str, sid: str, output: int = 8, text: str = "回答正文") -> None:
        # 真实内核的 model/response 一定带 blocks；缺 blocks 时壳会把流式行撤掉。
        self.add(
            "model/response",
            ts,
            {
                "step_id": sid,
                "blocks": [{"type": "text", "text": text}],
                "usage": {"input_tokens": 10, "output_tokens": output},
            },
        )

    def step_end(self, ts: str, sid: str) -> None:
        self.add("step/end", ts, {"step_id": sid, "stop_reason": "model_stop"})

    def end(self, ts: str) -> None:
        self.add("session/end", ts, {})

    def write(self) -> str:
        path = OUT / f"{self.sid}.jsonl"
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in self.rows) + "\n")
        return str(path)


def t(second: float) -> str:
    """相对 00:00:00 的秒数 → ISO 时间串。"""
    whole = int(second)
    frac = round((second - whole) * 1000)
    return f"2026-12-10T00:00:{whole:02d}.{frac:03d}Z" if frac else f"2026-12-10T00:00:{whole:02d}Z"


# 1) 缺首块：s1 定稿但没有 assistant/chunk（不进样本），s2 有 1000ms 首块 → 均值应为 1000ms
log = Log("aaaa1111aaaa1111aaaa1111aaaa1111")
log.start()
log.user(t(0), "缺首块那一轮")
log.turn(t(1), "t1")
log.step(t(2), "s1")
log.request(t(3), "s1")
log.response(t(9), "s1", output=5, text="缺首块那一轮的回答")  # 没有 chunk
log.step_end(t(9), "s1")
log.turn_end(t(9))
log.user(t(10), "有首块那一轮")
log.turn(t(11), "t2")
log.step(t(12), "s2")
log.request(t(20), "s2")
log.chunk(t(21), "s2", "block-start")
log.chunk(t(21.5), "s2", "text-delta", "回答二")
log.response(t(22), "s2", output=3, text="回答二")
log.step_end(t(22), "s2")
log.turn_end(t(23))
log.end(t(24))
log.write()

# 2) 时钟回拨：s1 首块早于请求 5s（不进样本），s2 首块 400ms → 均值应为 400ms
log = Log("bbbb2222bbbb2222bbbb2222bbbb2222")
log.start()
log.user(t(0), "时钟回拨那一轮")
log.turn(t(1), "t1")
log.step(t(2), "s1")
log.request(t(10), "s1")
log.chunk(t(5), "s1", "block-start")  # 早于 request
log.chunk(t(6), "s1", "text-delta", "回拨")
log.response(t(12), "s1", output=4, text="回拨")
log.step_end(t(12), "s1")
log.turn_end(t(13))
log.user(t(14), "正常那一轮")
log.turn(t(15), "t2")
log.step(t(16), "s2")
log.request(t(20), "s2")
log.chunk(t(20.4), "s2", "block-start")
log.chunk(t(20.6), "s2", "text-delta", "正常")
log.response(t(21), "s2", output=3, text="正常")
log.step_end(t(21), "s2")
log.turn_end(t(22))
log.end(t(23))
log.write()

# 3) 流式中：唯一一步还没定稿、首块也没到 → 无样本，界面必须显示「…」而不是 0
log = Log("cccc3333cccc3333cccc3333cccc3333")
log.start()
log.user(t(0), "还在流式的那一轮")
log.turn(t(1), "t1")
log.step(t(2), "s1")
log.request(t(3), "s1")
log.end(t(4))  # 故意不写 chunk / response / step/end：这一步永远是「未定稿」
log.write()

# 4) 全部定稿但都没有首块 → 无样本且不在跑，界面不应出现 TTFT（更不能是 0）
log = Log("dddd4444dddd4444dddd4444dddd4444")
log.start()
log.user(t(0), "两轮都缺首块")
log.turn(t(1), "t1")
log.step(t(2), "s1")
log.request(t(3), "s1")
log.response(t(8), "s1", output=2, text="缺首块一")
log.step_end(t(8), "s1")
log.turn_end(t(9))
log.user(t(10), "第二轮也缺首块")
log.turn(t(11), "t2")
log.step(t(12), "s2")
log.request(t(13), "s2")
log.response(t(18), "s2", output=2, text="缺首块二")
log.step_end(t(18), "s2")
log.turn_end(t(19))
log.end(t(20))
log.write()

# 5) 时间轴：五条交互，每条都有回答，正文够长以便滚动定位
log = Log("eeee5555eeee5555eeee5555eeee5555")
log.start()
for index in range(5):
    base = index * 10
    log.user(t(base), f"第 {index + 1} 条交互：请把第 {index + 1} 份笔记整理成摘要")
    log.turn(t(base + 1), f"t{index + 1}")
    log.step(t(base + 2), f"s{index + 1}")
    log.request(t(base + 3), f"s{index + 1}")
    log.chunk(t(base + 4), f"s{index + 1}", "block-start")
    log.chunk(
        t(base + 4.5),
        f"s{index + 1}",
        "text-delta",
        f"第 {index + 1} 份笔记的摘要：三行内容分别是 one two three，"
        f"这里再补一段足够长的话让消息行占出高度，方便验证时间轴定位。",
    )
    log.response(t(base + 5), f"s{index + 1}", output=40, text=f"第 {index + 1} 份笔记的摘要：三行内容分别是 one two three，这里再补一段足够长的话让消息行占出高度，方便验证时间轴定位。")
    log.step_end(t(base + 5), f"s{index + 1}")
    log.turn_end(t(base + 6))
log.end(t(60))
log.write()

# 6) 一步定稿 2000ms + 一步在跑（首块未到）→ 显示 2.0 s 且标 running
log = Log("ffff6666ffff6666ffff6666ffff6666")
log.start()
log.user(t(0), "一轮定稿一轮在跑")
log.turn(t(1), "t1")
log.step(t(2), "s1")
log.request(t(3), "s1")
log.chunk(t(5), "s1", "block-start")
log.chunk(t(5.5), "s1", "text-delta", "定稿那一轮")
log.response(t(6), "s1", output=9, text="定稿那一轮")
log.step_end(t(6), "s1")
log.turn_end(t(7))
log.user(t(8), "第二轮还在跑")
log.turn(t(9), "t2")
log.step(t(10), "s2")
log.request(t(10.5), "s2")
log.end(t(11))  # s2 未定稿，s1 已定稿
log.write()


# 7) 已有带 usage 的定稿步（缺首块）+ 一个未定稿步 → 无样本但 hasUsage 为真，界面应显示「…」
log = Log("9999aaaa9999aaaa9999aaaa9999aaaa")
log.start()
log.user(t(0), "定稿缺首块 + 在跑")
log.turn(t(1), "t1")
log.step(t(2), "s1")
log.request(t(3), "s1")
log.response(t(8), "s1", output=4, text="没有首块但有 usage")
log.step_end(t(8), "s1")
log.turn_end(t(9))
log.user(t(10), "第二轮在跑")
log.turn(t(11), "t2")
log.step(t(12), "s2")
log.request(t(12.5), "s2")
log.end(t(13))
log.write()

print("written:", sorted(p.name for p in OUT.glob("*.jsonl")))
