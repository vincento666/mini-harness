# host-session-title：真实端点验收（完成判据的第二半）

**日期**：2026-12-08。**性质**：真实 host 子进程 + 真实 HTTP；会话用 mock provider 创建
（本 change 不经过模型，判据与模型无关）。**环境**：macOS loopback，aiohttp 3.14.5，
临时 token；工作区、会话目录、技能目录与日志夹具都在临时目录。

## 夹具

- 工作区含 `.minihns/skills/review/SKILL.md`（`name: review`），mock fixture 回一句 `好`。
- `run` 会话用独立 `--session-dir`，一条 `-p "整理报告"`，一条 `-p "   "`。
- 索引夹具由 `EventLog` 生成：`injected-only` 只有 `workspace-instructions` 与
  `source.kind == "goal"` 的 `user/message`；`old-style` 的首条 `user/message` 缺 `source`。
- 子会话夹具：父回合声明 `subagent`，参数 `{"task": "子任务"}`。

## 实测

| 判据 | 期望 | 实测 |
|---|---|---|
| 新会话列表 `title` | id 前 8 位 | `ce4c1898` |
| 新会话详情 `title` | 同上 | `ce4c1898` |
| 首条 `"  帮我\n修一下   这个 bug  "` | `帮我 修一下 这个 bug` | 同左 |
| 第二条消息 | 不覆盖 | `帮我 修一下 这个 bug` |
| 首条恰为 id 前 8 位，再发第二条 | 不覆盖 | `7dcfa7ca` |
| 80 码点消息 | 长度 80 | 80 |
| 81 码点消息 | 长度 81 / 以 `…` 结尾 / 前 80 码点不变 | `81/True/True` |
| 空串与纯空白消息 | 400 | 400 / 400 |
| 空消息后再发 `"真正的任务"` | `真正的任务` | 同左 |
| 技能命令 `review 检查一下` | 202 | 202 |
| 技能命令 `title` | `/review 检查一下` | 同左 |
| 列表与详情 `title` | 相等 | 相等 |
| `DELETE` 响应 `title` | 与详情相等 | 相等 |
| `POST resume` 响应 `title` | 与详情相等 | 相等 |
| `run -p "整理报告"` | `整理报告` | 同左 |
| `run -p "   "` | id 前 8 位 | `592c9ced` |
| 注入消息日志 | id 前 8 位 | `injected` |
| 旧日志缺 `source` | 首条内容 | `旧日志的任务` |
| 子会话 | 委派任务 | `子任务` |

**结论**：20 项全部 PASS，无 FAIL；本 change 的真实端点那一半验收通过。

## 复跑方式

验收脚本是临时文件（`/tmp/verify_title.py`），逻辑与 `tests/test_cli_host_title.py` 同源；
它起真实 `minihns host` 子进程、用真实 HTTP 跑上表。仓库内 CI 判据来自
`tests/test_cli_host_title.py`（seam ⑥），不依赖这张表。
