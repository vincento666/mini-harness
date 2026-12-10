# shell-s1-conversation — 真实端点验收

**状态**：完成。**日期**：2026-12-10。**端点**：OpenRouter `qwen/qwen4-35b-a3b`。

## 1. 真实流式冒烟（已跑）

命令：

```bash
uv run minihns run --provider openrouter --model qwen/qwen4-35b-a3b --stream \
  --session-dir /tmp/s1-real/sessions --workspace /tmp/s1-real/ws \
  -p "只回答两个字：收到"
```

观察：

- 退出码 `0`，输出 `[thinking] …` 与 `[answer] 收到`。
- session JSONL 记录 `assistant/chunk` 7 条（`block-start(kind=reasoning)` + reasoning/text 增量），随后 `model/response`、`step/end`、`turn/end`、`session/end`。
- 说明：真实端点确实产出 durable chunk，壳的 durable-only 流式路径有真实输入。

## 2. 控制面写文件审批（已跑）

`minihns host --http --provider openrouter --model qwen/qwen4-35b-a3b --approval-timeout 60`，工作区 `/tmp/s1-real/ws2`，经 HTTP 事件流自动应答审批。

| 场景 | 观测 | 结果 |
|---|---|---|
| 批准 | `assistant/chunk` 17 条；`approval/request` → `approval/response(APPROVED)`；`tool/call` → `tool/result(OK)`；`s1-real.txt` 存在；`turn/end` | PASS |
| 拒绝 | `approval/response(DENIED)`；`tool/result(DENIED_BY_APPROVAL)`；`denied.txt` 不存在；轮正常 `turn/end` | PASS |
| 取消 | 审批通过后 `POST /cancel` 返回 `202 {cancelled:true}`；`tool/cancelled` 与 `error/abort` 写入；`turn/end`；`sleep 10` 未跑完 | PASS |

取消场景没有 `model/response.interrupted=true`：这一轮模型只产出工具调用、没有正文，按契约「只有已流出内容才标 interrupted」不写该标记；壳以 `tool/cancelled` + `turn/end` 呈现取消，符合设计。

## 3. 结论

真实端点下的流式正文/思考、批准、拒绝、取消四条链路均跑通，且与壳消费的 durable 形状一致。真实审批/拒绝/取消证据：session `05304d78…`、`941fda25…`、`81176ddd…`（`/tmp/s1-real/sessions2/`）。
