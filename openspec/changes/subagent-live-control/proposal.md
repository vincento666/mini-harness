# subagent-live-control（Agent Team C-02）：proposal

> 基线 `exp/agent-team-0.1.5@edba530`（1.1 活登记与 1.3 结构化回执均已合入该提交）。单写线分支 `change/subagent-live-control` 自该提交切出，不走 `main`；本 change 只写规格（proposal / design / tasks 与两个 spec delta），**不含产品代码**；UAT 骨架作为独立后续素材，**不随本 propose 提交**。

## 术语

- **运行中子会话** / **活登记表**：沿用 1.1 口径（`HostState.children`，进程内、不落盘、不占根配额）。
- **取消句柄**：子会话自己的 `asyncio.Event`——`spawn` 传给 `run_session_env(cancel=…)` 的那一个（`src/mini_harness/tools/subagent.py:238`）。

## Why

1.1 让宿主**看得见**运行中的子会话，但没有**停得下**的通道：`POST /sessions/{id}/cancel` 只查 `state.sessions`（`src/mini_harness/cli/host.py:896-903`），子会话 id 一律 `404`；而子会话的 `child_cancel` 是 `spawn` 的局部变量，宿主根本拿不到。于是「停掉一个跑飞的子会话」只剩两条歪路：等它自己结束，或取消父轮——后者把父轮一起打成 `ABORTED`。C-02 补的是宿主 → 子的取消通道。

## What Changes

1. **句柄随起跑登记**：`ChildEntry` 增加 `cancel: asyncio.Event`；`spawn` 经 `on_child_started` 的第四参把它交给宿主，**登记与句柄在同一次调用里完成**，因此不存在「列表可见、取消却 404」的窗口。
2. **宿主路由**：`_cancel_session` 先查根会话（现状一字不改），再查活子会话；命中子会话即 `set()` 其句柄并 `202 {"cancelled": true}`，**不等**子日志闭合。
3. **取消的语义**：子会话按 `ABORTED` 收尾（`error/abort` → `step/end` → `turn/end` → `session/end`），**父轮不取消**；父那条 `tool/result` 沿用既有映射（`ABORTED` → `OK`），且**不带** `subagent` 回执（1.3 的 A 裁决，不是 1.3 的回执形状）。
4. **三态返回**：运行中子会话 `202`；已知但未在跑（空闲根、已收尾子会话）`200 {"cancelled": false}`；未知 id `404 SESSION_NOT_FOUND`。
5. **冻结面不动**：`protocol` 仍 `1`、`features` 仍 `["delta","chunks"]`、`capabilities` 五键、路由清单、`GET /sessions` 九键、父 SSE 帧序列全不变。

## 明确不做

- C-06 roster、C-07 消息、C-08 预算；Team 面板与任务板；壳的取消按钮与渲染。
- 不改 `turn_loop.py`、不改 `tools/dispatch.py` 的取消兜底、不改普通 subagent 默认行为（无取消时逐点等价）。
- 不新增端点路径、不新增 durable 事件、不写父日志、不改主规格（delta 只在本 change 目录，归档时 sync）。
- 不做可续聊（interrupt 之后继续发消息）、不做跨重启的句柄恢复（沿用 1.1 的 R-1 边界）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| 1.1 活登记（`ChildEntry` / `on_child_started` / 读面合并） | 已合入 exp（merge `41fb914` / `a53e48a` / `6cd5002` / `167a839`） | 本 change 的底座 |
| 1.3 回执 +「取消不带回执」A 裁决 | 已合入 exp（`edba530`） | 沿用其形状，不重新裁定 |
| 1.2 `subagent-live-visibility` | **未合入** exp（分支 `change/subagent-live-visibility@bef1d92`；其对 `edba530` 的 diff 反向删除了 1.3 产物，需先 rebase） | 同写面：`ChildEntry` 与 `cli/host.py`；**串行**，后合者负责 rebase |
| C-03 / C-06 | 未开工 | 与本 change **串行，不并行**（同一写面：会话读面与登记表） |

## 改动白名单（唯一写者）

本分支（propose）只写 `openspec/changes/subagent-live-control/**`（UAT 骨架作为独立后续素材，不随本 propose 提交）；`src/**`、`openspec/specs/**`、`turn_loop.py`、`main` 一律不碰。

apply 阶段的落地面（另立分支，列出来供人审范围）：`src/mini_harness/session/host.py`、`src/mini_harness/cli/host.py`、`src/mini_harness/session/delegation.py`、`src/mini_harness/tools/subagent.py`、`tests/test_subagent.py`、`tests/test_cli_subagent.py`。本分支是该 change 目录的**唯一写者**，其它并行轨不得改这些文件。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | `POST /sessions/{child}/cancel` → `202`、`{"cancelled": true}`；子日志最后一条是 `session/end` 且 `payload.stop_reason == "ABORTED"` | `uv run pytest tests/test_cli_subagent.py -k child_cancel` |
| A2 | 父轮继续：父 `turn/end.stop_reason == "MODEL_COMPLETED"`、父日志无 `error/abort`、父会话不结束 | 同上 |
| A3 | 父 `tool/result`：`payload` 无 `subagent` 键、`outcome == "OK"`、`content` 含 `（ABORTED）` | `uv run pytest tests/test_subagent.py -k aborted_child` |
| A4 | 三态：空闲根 `200 {"cancelled": false}`、已收尾子 `200 {"cancelled": false}`、未知 id `404 SESSION_NOT_FOUND` | `uv run pytest tests/test_cli_subagent.py -k cancel_status` |
| A5 | 零回归：既有判据一行不改、全绿 | `uv run pytest -q` + 四道门禁（ruff / ruff format / `mypy --strict` / coverage ≥ 94） |
| A6 | 冻结面：`protocol=1`、`features` 两项、`capabilities` 五键、九键读面、路由清单、父 SSE 帧序列 | `uv run pytest tests/test_cli_host_protocol_surface.py` |

## 回滚

`git revert` 整支 change 即回基线：句柄只是 `ChildEntry` 的内存字段，路由只是既有端点多查一张表。没有 durable 格式、没有协议面、没有配置项、没有迁移；回滚后日志里那条 `ABORTED` 子会话仍是合法记录。

## 可逆性

**完全可逆**。唯一持久痕迹是被取消那次子会话自己的日志与索引条目（`ABORTED` 收尾），回滚不产生孤儿、不需要数据迁移、不需要重放。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `POST /sessions/{id}/cancel` 只查 `state.sessions`，子 id 一律 404（`cli/host.py:896-903`） | measured（读码，基线 `edba530`） |
| 子 `cancel` 是 `spawn` 局部变量（`tools/subagent.py:238`），宿主无句柄 | measured（读码） |
| `ABORTED` 子会话在 `_child_outcome` 落到 `status="ok"` → 结果词 `OK`（`tools/subagent.py:466-479`） | measured（读码）；该路径今天不可达，本 change 首次让它可达 |
| 父轮不因子的取消而取消 | inferred（父轮 cancel 与子 cancel 不同源；由 A2 钉住） |
| 取消在 provider 层与步边界生效，不保证瞬时 | inferred（`turn_loop.py:1607-1615` 把 `cancel` 传给 provider；`_race_with_cancel` 打断在跑的工具调用） |
| 1.2 分支需先 rebase（其 diff 对 `edba530` 反向删除 1.3 产物） | measured（`git diff edba530 change/subagent-live-visibility`） |
| DSH 的 interrupt 语义（接受即返回、abort 只在子 transcript 可见） | measured（一手 README 与 `types.ts`，见 design §7） |
| 取消延迟的具体毫秒数 | guess（不作判据，不承诺） |

## DSH 对齐（一手，commit `fcc0ad46`）

- **aligned**：取消通道是 spawn 时传入的 `AbortSignal`，发布之后仍然有效（`packages/subagent/subagent/src/types.ts:162-169`）→ mini 把 `child_cancel` 交给宿主，由子会话自己按 `ABORTED` 收尾，不另造通道。
- **aligned**：「调用在接受停止请求时返回，不等目标静止」（`packages/subagent/tool-subagent-control/README.md:51`）→ `202` 立即返回，判据只钉子日志在本 change 内闭合，不钉响应时刻。
- **aligned**：「被打断那一轮的 abort 只在子会话自己的 transcript 里可见」（同上 `:157`）→ 父 `tool/result` 词不变、无回执、父日志不新增记录。
- **aligned**：「本地目标只停当前轮，后续消息排队待发、后代继续跑」（同上 `:51`）→ mini 深度为 1 无后代；父轮继续；普通 subagent 的 one-shot 语义不变。
- **simplified**：DSH 的 interrupt 是**模型可见的工具** + 按名字寻址 + 成员权限校验（self / sibling / stale / 非祖先报错，`:51,153`）；mini 只有宿主 HTTP 面 + 按 `session_id` 寻址，没有名字解析与成员权限（属 C-06 / C-07）。
- **simplified**：DSH 对「缺失或已收尾」的目标仍返回接受行（`:153`）；mini 按既有 `SESSION_NOT_FOUND` / `{"cancelled": false}` 口径处理（design §6 F2，待人裁）。
- **deferred**：DSH 的「中断后可续聊」与 `dispose` 的 quiescence 等待（`types.ts:307`）；mini 的普通 subagent 仍是同步 one-shot。
