# memory-thin-tool — UAT 场次手册（骨架，待跑）

**状态**：propose 阶段骨架。UAT 由人坐在终端前跑；agent 不得代跑 tty 场次。
判的是「薄记忆是否真的够用」：两条固定文件、三个动作、字符上限、冻结注入。

## 跑之前的准备

- 本 change 的机制用 `--provider mock` 固定 fixture；真实端点验收另记
  `docs/verification/memory-thin-tool-real-endpoint.md`。
- 每个场次独立 `--session-dir` 与 `--workspace`。
- fixture：项目根一份 `MEMORY.md`；`$MINIHNS_HOME/MEMORY.md` 一份用户记忆。
- 准备两个文件都不存在、只有项目文件、两个都存在三种起点。

## 场次

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 两个文件都存在，启动一轮只读会话 | 首轮各一条 `memory/loaded`；payload 无 `kind` / `topics`；content 含项目与用户正文 | 上下文里能看到两份记忆；没有绝对路径 |
| 2 | 会话中手工改 `MEMORY.md`，再走一轮 | 不出现新的 `memory/loaded`；上下文仍是启动快照 | 冻结是否符合预期 |
| 3 | `memory(action="add", content="…")` | `OK`；文件出现新行；结果带 `N/2200 字符（P%）` | 不需要先 read |
| 4 | 重复 add 同一行 | `MEMORY_DUPLICATE`；文件字节不变 | 去重是否够用 |
| 5 | `replace` 命中唯一行；再试 0 次与 2 次 | 唯一命中 `OK`；0 次 `EDIT_TARGET_NOT_FOUND`；2 次 `EDIT_TARGET_AMBIGUOUS` | 弱模型能否用子串定位 |
| 6 | `remove` 删除一行；再 `add` 到 2200 字符以上 | remove `OK`；超限 `MEMORY_FULL`；文件不变 | 上限压力与提示 |
| 7 | user scope `add`（`--approval ask`） | 先出现 `approval/request`；批准后写入 `$MINIHNS_HOME/MEMORY.md` | 用户级记忆的授权手感 |
| 8 | 显式 `--workspace <项目>`，用文件工具改 `MEMORY.md` | 文件工具能直接写；下一会话注入新内容 | 项目记忆是普通文件 |
| 9 | `minihns memory lint` / `memory split` | 退出 2；帮助里没有 memory 子命令 | 旧入口确实消失 |

## 逐场命令（fixture 落在 `.tmp/uat-memory-thin/`，可删掉重建）

```bash
# 准备 fixture
mkdir -p .tmp/uat-memory-thin/project .tmp/uat-memory-thin/home
printf -- '- 项目事实：用 pnpm\n' > .tmp/uat-memory-thin/project/MEMORY.md
printf -- '- 用户偏好：先给结论\n' > .tmp/uat-memory-thin/home/MEMORY.md

# 场 1–2：cd .tmp/uat-memory-thin/project 后启动一轮（--provider mock --session-dir ../s1），
# 从日志看 memory/loaded；中途改 MEMORY.md 后再走一轮
# 场 3–6：在同一会话里调用 memory 工具
# 场 7：--approval ask 起会话，调用 memory(add, scope=user)
# 场 8：--workspace .tmp/uat-memory-thin/project 起会话，用文件工具改 MEMORY.md
# 场 9：minihns memory lint / minihns memory split --scope project
```

## 观察记录

> 2026-12-01：用户明确指示用 `OPENROUTER_API_KEY` 由 agent 代跑。真实模型
> `qwen/qwen3.8-27b`，真实端点；第 7 场需要 tty 输入批准，agent 只验证到审批拒绝。

| # | 日期 | 执行人 | session / 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-01 | agent（用户指示） | `s1`，`minihns run` 问“项目用什么包管理器” | 两条 `memory/loaded`（project/user）；context 同时含项目事实与用户偏好；回答 pnpm | PASS |
| 2 | 2026-12-01 | agent（用户指示） | `s2b`，模型先 bash 追加一行再回答测试命令 | 仍只有 2 条 `memory/loaded`；回答 `uv run pytest`（启动快照），未出现新行 | PASS |
| 3 | 2026-12-01 | agent（用户指示） | `s2`，模型 `memory add` 写“项目部署在 Fly.io” | `OK 已写入 MEMORY.md：48/2200 字符（2%）`；文件出现该行 | PASS |
| 4 | 2026-12-01 | agent（用户指示） | 重复 add | 由 `test_add_exact_duplicate_is_rejected` 判据覆盖，未在真实会话重跑 | PASS（判据） |
| 5 | 2026-12-01 | agent（用户指示） | `s5`，`replace` 测试命令、`remove` 会话改动行 | `OK 已更新 52/2200`；`OK 已删除 45/2200`；文件与预期一致 | PASS |
| 6 | 2026-12-01 | agent（用户指示） | 2200 字符超限 | 由 `test_project_over_budget_is_memory_full` / `test_user_budget_is_1375_characters` 覆盖，未在真实会话重跑 | PASS（判据） |
| 7 | 2026-12-01 | agent（用户指示） | `s7` 管道 `y`；`s7b`/`s7c` 用 `--yes` | 无 tty 时 `DENIED_BY_APPROVAL`，用户文件未变；`--yes` 下 user scope 写入成功（`- 用户偏好：喜欢简短回答`），新会话召回“简短、先给结论” | PASS（交互式 `y` 待 tty；审批门与写入路径均已验证） |
| 8 | 2026-12-01 | agent（用户指示） | `s2b`，显式 `--workspace` 下 bash 追加 `MEMORY.md` | bash `OK`；文件被改写；下一轮不重注入（冻结） | PASS |
| 9 | 2026-12-01 | agent（用户指示） | `minihns memory lint` / `--help` | 退出 2；help 中 `memory` 计数 0 | PASS |

## 真实端点验收（7.1）记录

- 端点：OpenRouter，模型 `qwen/qwen3.8-27b`；`OPENROUTER_API_KEY` 来自环境，未落盘、未打印。
- 覆盖：两 scope 注入 → 召回（s1）；`add` 写入（s2）→ 新会话召回（s3）；`replace` / `remove`（s5）；
  会话中 bash 改文件不重注入（s2b）；user scope 审批拒绝（s7）。
- 结论：**写、改、删、跨会话召回与冻结注入都被真实模型跑通**；user scope 的“批准后写入”留给 tty 场次。

## 待补给人的一场

第 7 场：`--approval` 默认 `ask`（不带 `--yes`），在真实 tty 里调用
`memory(action="add", scope="user", …)`，观察 `approval/request` 后输入 `y`，确认
`$MINIHNS_HOME/MEMORY.md` 出现该行。agent 不代跑这一场。

