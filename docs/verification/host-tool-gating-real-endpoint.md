# 真实端点：host-tool-gating

**日期**：2026-12-08。**端点**：OpenRouter `https://openrouter.ai/api/v1` ·
`qwen/qwen4-35b-a3b` · `OPENROUTER_API_KEY`（只读环境文件，未打印密钥）。**出口**：
`--proxy http://127.0.0.1:7897`（本机直连推理 400 的既有出口）。

## 场次：run 入口的读写任务

- 工作区 `/tmp/hostgating.ws.xu1cQ2`（README.md 只有一行说明）；隔离
  `MINIHNS_HOME=/tmp/hostgating.home.T76hxa`。
- 命令：`minihns run -p "请读取工作区的 README.md，把它的第一行原样写入 summary.txt，然后告诉我写好了。" --provider openrouter --proxy http://127.0.0.1:7897 --workspace <ws> --session-dir <ws>/sessions --yes --max-steps 8`
- 会话：`411f2c0c760a48769eb33283457e33b9`。

## 观察

| 判据 | 实际 | 判决 |
|---|---|---|
| `session/start.payload.entry` | `run` | PASS |
| `session/start.payload.capabilities` | `[]` | PASS |
| `session/start.payload.tools` 不含 `present` / `ask_user` | 交集为空 | PASS |
| 三次 `model/request.tools` 都不含宿主工具 | 全为 False | PASS |
| 模型仍完成读 + 写 | `read(README.md, limit=1)` → `OK`；`write(summary.txt)` → `OK`（29 字符） | PASS |
| 产物内容 | `summary.txt` 与 README 首行逐字相同 | PASS |
| 收尾 | `turn/end` 为 `MODEL_COMPLETED`，无 failure_code | PASS |

## 结论

`run` 入口在真实端点上按契约移除了 `present` / `ask_user`，`capabilities` 为空；工具面变小后
模型仍能完成一次读文件 + 写文件的闭环。审批场次在 UAT 的 S6 单独验。
