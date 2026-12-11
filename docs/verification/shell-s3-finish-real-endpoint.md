# shell-s3-finish — 真实端点验收

**日期**：2026-12-10 · **端点**：OpenRouter `qwen/qwen4-35b-a3b`（真实网络，非 mock）· **执行**：S3 实现者驱动、独立代理复判见 `shell-s3-finish-uat.md`。

## 环境

- workspace `/tmp/s3-real/ws`，含 `MEMORY.md`（索引模式）与 `.minihns/memory/topics/{alpha,beta}.md`。
- `minihns host --http --port 19431 --allow-auto-approval --provider openrouter --model qwen/qwen4-35b-a3b --workspace /tmp/s3-real/ws --session-dir /tmp/s3-real/sessions`
- `minihns web --port 19441 --upstream http://127.0.0.1:19431 --static-dir shell/dist`
- 会话 `e311899f53f94797b6a2cd4f5ed3dd57`，1 轮 / 1 步 / 0 工具，`turn/end` 于 seq 22。

## CLI 计量

```
uv run minihns usage e311899f53f94797b6a2cd4f5ed3dd57 --session-dir /tmp/s3-real/sessions
{"steps": [{"step_id": "t1", "input_uncached": 4542, "cache_read": 0, "cache_write": 0, "output": 18}],
 "total": {"input_uncached": 4542, "cache_read": 0, "cache_write": 0, "output": 18}, "cost": null}
```

## 壳内观测（Playwright 驱动真实 web）

| 判据 | 观测 | 结果 |
|---|---|---|
| 记忆徽标 | `记忆 project`；展开 `2 个 topic`，列出 `topics/alpha.md`、`topics/beta.md`（来自最新 `memory/loaded`，`kind=index`） | PASS |
| 计量与 CLI 零误差 | 壳内四桶 `4542 / 0 / 0 / 18`，与 `minihns usage` 逐桶相等；步集合同为 `t1` | PASS |
| 窗口占用 | `4542+0+0+18 = 4560 / 128000`，占用率 3.6%，`data-level=normal`，reserve 线由 `8192/128000 = 6.4%` 给出 | PASS |
| 轨迹 | chips `总时长 5s · 轮数 1 · 步数 1 · 工具调用 0`；角色集合 `SYSTEM / USER / CONTEXT / ASSISTANT`；步末速率 `17 tok/s`（18 token / 1.06s） | PASS |
| 回放 | 点「重放」进入 `重放中 · seq -1` 起始态，停止后恢复投影 | PASS |
| 主题 | 切深色 `data-theme=dark`、`color-scheme=dark`；切浅色 `data-theme=light` | PASS |
| 压缩行 / context 横幅 | 真实会话未触发 compaction 与 `error/context`；由 E2E 合成日志覆盖（S3 E2E 用例 1） | 由 E2E 覆盖 |
| 只读回放 | 结束会话的等价路径由 E2E 合成 ended 会话覆盖；真实会话只读了 1 轮后停止 host | 由 E2E 覆盖 |

## 结论

真实端点下记忆徽标、计量（与 CLI 零误差）、窗口占用、轨迹与回放、主题均按规格工作。压缩行与 context 横幅无法由正常真实轮次稳定触发，按 tasks 7.2 以合成 durable 日志的 E2E/单测覆盖，不冒充真实轮次证据。

## R2 返工后的真实端点复验（2026-12-11）

同一个真实 OpenRouter 会话（`贪吃蛇`，host `127.0.0.1:19451` / web `127.0.0.1:19461`，静态 `shell/dist` 用返工后代码重建）上复验折叠与主题：

| 判据 | 观测 | 结果 |
|---|---|---|
| 任务头位置与数量 | 画布只有一个 `task-summary`，`compareDocumentPosition` 判定在所有 `message-row` 之前；文案 `已完成 · 用时 962s · 43 步 · 33 次工具调用` + `已编辑 6 个文件 · 已读取 2 个文件 · 已执行 14 条命令` | PASS |
| 展开粒度 | 点击 `task-summary` 后 `data-expanded` 由 false→true，轮分隔与整段过程行出现；再次点击全部收起，摘要条自身位置不变 | PASS |
| 浅色围栏卡对比 | `color rgb(146,64,14)` / 标题 `rgb(120,53,15)`，底色 `rgba(255,251,235,.2)`，约 7:1；`showCodes=false` 时不渲染 `<code>` | PASS |
| 主题持久化 | 刷新后 `data-theme` 仍为 `light` | PASS |

驱动方式：Playwright 脚本直连真实 web（预置 localStorage 令牌与 `shell:settings:1`），只读观察，无写请求。
