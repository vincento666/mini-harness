# agent-team-idle-reclaim：UAT（独立执行与判决）

**日期**：2026-12-22。**执行**：测试工程师（独立会话 `agv2_f0ca96fb…`，非实现者）；**判决**：测试工程师本人。实现者 = 开发工程师（`agv2_dc7d3d02…`），未参与本轮任何场次的执行或判决。

**判决只看裸词**：`PASS` / `PASS WITH FINDINGS` / `FAIL` / `BLOCKED`。

## 环境（实测，不抄实现者叙述）

- 交付树：`git fetch origin change/agent-team-idle-reclaim` → 远端 `8b0373c07dc75adf3c16a828a973f43d69589a3d`（与任务卡给的开发 HEAD 一致）；基线 `7b8e3ebea3cf69b32c35a114d2e7a0187b431f96`（= 远端 `change/agent-team-cancel-propagation`）。
- 复现：`git worktree add --detach /tmp/bl03-apply 7b8e3eb` → `git am patches/000{1..5}` → 得到 `2096f0b`，`HEAD^{tree} = 8f2d4cc13c0f201f6c83dcf8c244bfac6bbfaa93`，与 `8b0373c^{tree}` **同值**，`git diff HEAD 8b0373c` 为空（逐字节一致）。
- 共享盘产物 `SHA256SUMS` 全 **23/23** 个文件 `OK`。
- UAT 开始前 `git status --short`：空（三个 worktree 均 `git status --short` 无输出；工作区未改代码、未推送）。
- 跑法：`/tmp/bl03-apply/.venv/bin/python`（`UV_FROZEN=1 uv sync --frozen` 装的锁文件环境）直接跑；观察全部来自**自写探针** `/tmp/qa/qa_probe.py`（只读会话日志、`GET /sessions`、`DelegationState`、`HostState.children`），断言不复用实现者的判据文件。
- 真实端点：`--proxy http://127.0.0.1:18080`（本机直连 `api.deepseek.com` 超时、走代理 200；harness 按设计只认显式 `--proxy`，不吃 `HTTPS_PROXY`）。

## 场次与观察表

| 场 | 场景 | 操作 | 期望观察 | 原始证据（实测） | 判决 |
|---|---|---|---|---|---|
| U1 | 超时真的回收 | `[team] idle_timeout_seconds = 1.0`，Lead 派 1 名成员、收尾后不发消息 | ≤5N 内子日志末条 `session/end`；`GET /sessions` 为 `ended`；活登记表不含它；`delegation` 收敛；Lead 恰 1 条 agent 来源 `user/message` | 从「观察到 `idle`（末条 `turn/end`）」到条目消失 **1.033 s**；子日志 9 条、末条 `session/end`、`{"steps":1,"stop_reason":"MODEL_COMPLETED"}`、`session/end` 恰 **1** 条；`GET /sessions` → `"ended"`；`delegation.active=0`、`member_tasks=[]`；`children`（本 roster）`[]`；Lead 的 agent 通知 **1** 条（`evidence/u1-reclaim.json`） | PASS |
| U1b | 额度真的还回来（U1 的目的面） | `N = 0.5`，一次派 8 名（`MAX_MEMBERS = 8`）占满额度，再派第 9 名；等全部回收后再派 | 第 9 名被拒；回收后额度归零且能再派 | 前 8 名 `OK`、第 9 名 `ACTIVATION_LIMIT_REACHED`（`每个父会话最多 8 个活跃子代理，第 9 个被拒绝`）；`active=8` → 全部回收耗时 **0.71 s** → `active=0`、`member_tasks=[]`；回收后再派 `OK`，`children=["m0"]`（`evidence/u1b-quota.json`） | PASS |
| U2 | 默认关闭 | 配置里**不写**该键，成员收尾后 3.5 s 静默窗口（70 次采样，50 ms 一次） | `status == "idle"`、`last_seq` 不变、无 `session/end`、条目仍在 | 新树：`team_idle_seconds == 0.0`、`last_seq` 恒 7、`end_seen=false`、日志字节全等（6949 B）、条目仍在、`GET /sessions` → `"idle"`、`delegation.active=1`。基线树同法跑：`SessionSettings` **没有** `team_idle_seconds` 字段、同样 70 次采样、`last_seq` 恒 7、日志 6949 B、`end_seen=false`、`status="idle"`。跨树归一化比对（抹掉 session_id/时间戳/临时路径）后，唯一差异是 `fixture` 临时路径，事件类型序列逐条相同（`evidence/u2-default-{new,base}.json`） | PASS |
| U3 | 超时前有消息 | `N = 1.0`，成员 `idle` 后 0.4 s 发一条团队消息 | `turn/start` 计数 +1、此刻无 `session/end`、条目仍在 | `send_message` → `OK`；0.419 s 时 `turn/start` 计数 1 → 2；该刻 `session/end` **不存在**、条目仍在；第二轮跑完末条仍是 `turn/end`（未被回收）（`evidence/u3-message.json`） | PASS |
| U4 | 终态词沿用最后一轮 | 回收发生后读子日志全量 | `session/end.stop_reason` == 最后一轮 `turn/end.stop_reason`；键集合 `["steps","stop_reason"]`；全事件在词表内、无 `team/*` | 末轮 `turn/end.stop_reason = "MODEL_COMPLETED"`，`session/end.stop_reason = "MODEL_COMPLETED"`；`session/end` 键集合 `["steps","stop_reason"]`；事件类型 9 种全部 `is_known_type == True`；`team/*` 事件 **0** 条；`team_idle` 字符串不出现在任何 payload（`evidence/u1-reclaim.json`、`evidence/u8-real.json`） | PASS |
| U5 | 取消优先 / 收尾唯一 | ① `N = 0.05`，`idle` 时置取消位；② `N = 5.0`，`idle` 时置取消位；各配一名走 `team_stop` 的对照成员 | 两场都 1 s 内收尾（远早于 `N`）；`session/end` 恰 1 条；词 == 最后一轮；与 `team_stop` 逐字段同形 | ① 取消到条目消失 **0.021 s**，`session/end` 1 条，`MODEL_COMPLETED` == 末轮词；② 取消到消失 **0.021 s**（远早于 5 s），1 条、同词；对照 `team_stop` 的 `session/end` 也是 `{"steps":1,"stop_reason":"MODEL_COMPLETED"}`，两场 `same_shape_as_team_stop = true`（`evidence/u5a-cancel-tiny.json`、`u5b-cancel-long.json`） | PASS |
| U6 | 配置取值域与闸门 | 单元级 `build_team_idle_timeout` / `build_team_budget` + **真实配置文件 CLI 黑盒** | 缺省/缺键 → `0.0`；`0`/`0.5`/`2` 接受且整数读成浮点；`-1`/`true`/`"1"` → `CONFIG_INVALID_VALUE`；`[team] max_members`/`presets` 仍 `CONFIG_UNKNOWN_KEY`；失败不建日志 | 单元：`None→0.0`、`{}→0.0`、`0→0.0(float)`、`0.5→0.5`、`2→2.0(float)`；`-1`/`-0.5`/`true`/`false`/`"1"`/`[1]` → `CONFIG_INVALID_VALUE`。CLI（`minihns run`，真实 toml）：负数/bool/字符串 → **退出码 2** + `INVALID_ARGUMENT: [team] idle_timeout_seconds 必须是 0 或正数（0 表示关闭）`、`sessions/*.jsonl` **0 个**；`max_members`/`presets` → 退出码 2 + `[team] 里有未知的键：…`、**0 个**日志；`idle_timeout_seconds = 2` → 退出码 0、建 1 条日志。D-1 复核：`build_team_budget` 只把字面量换成 `_TEAM_KEYS`（`src/mini_harness/config/assembly.py` diff 的 3 行内），预算解析代码 0 行改动（`evidence/domain.json`） | PASS |
| U7 | 形状与不回归 | 四道门禁 + `openspec validate --strict` + 根 `session/start` 键集合 | 门禁四道退出码 0、`TOTAL` ≥ 94%；`openspec validate agent-team-idle-reclaim --strict` valid；根 `session/start` 键集合 == `ROOT_START_KEYS`；`team_idle_seconds` 不出现在任何 payload | `ruff format --check` → `173 files already formatted`（0）；`ruff check` → `All checks passed!`（0）；`mypy --strict src` → `Success: no issues found in 62 source files`（0）；`coverage run -m pytest -q` → `1687 passed, 29 skipped in 813.45s`（0）；`coverage combine` → `Combined 396 files`；`coverage report --fail-under=94` → `TOTAL 9391 530 94.36%`（0）；`openspec validate agent-team-idle-reclaim --strict` → `Change 'agent-team-idle-reclaim' is valid`；根 `session/start` 键集合 23 个与 `tests/test_team_restart_semantics.py:ROOT_START_KEYS` 逐个相同；`team_idle` 不出现在任何 payload（`evidence/g1…g6*.log`、`evidence/u1-reclaim.json`） | PASS |
| U8 | 真实端点（补做） | `[team] idle_timeout_seconds = 2.0`，DeepSeek `deepseek-chat` 真实模型跑一轮，然后不派消息 | 真实成员空闲后按配置回收；词沿用；恰 1 条 `session/end` | 真模型回 `"收到"`（`usage.input_tokens=231`、`cache_read_tokens=5120`，`error/model` 0 条）；从真实 `idle`（末条 `turn/end`）到回收 **2.03 s**（配置 2.0）；`session/end` 1 条、`MODEL_COMPLETED` == 末轮词；`GET /sessions` → `"ended"`；`delegation.active=0`；Lead 通知 1 条（`evidence/u8-real.json`） | PASS |

## 判词

**总判：PASS WITH FINDINGS。**

- 逐场理由：U1–U8 全部达标（见上表「判决」列），无 FAIL、无 BLOCKED。
- 与实现者叙述的差异（三条，都不改变结论）：
  1. **逐文件改动行数**：MANIFEST §6 与 design §9 写 `assembly.py +19/−1`、`settings.py +3`、`tests +354`；最终树实测是 `+18/−1`、`+2`、`+356`（总数 `396 + / 4 − = 400` 与叙述一致，逐文件明细不符——那组数字与中间提交 `fa0191f` 的读数更接近，但 `tests` 也不等于 363）。**规模结论（≤400 行 / 6 文件）成立**，只有明细读数不准。
  2. **U2 的「等价」取证方式**：实现者的判据是同一进程内字节全等；本轮补做了「基线树 vs 新树」两棵树各跑一次静默窗口后归一化逐条比对，结论同为等价（唯一差异是临时 `fixture` 路径）。
  3. **真实端点**：实现者报「未跑」；本轮用 `--proxy`（env 代理对 harness 无效，这是设计）跑通 1 场，判据与 I1 / I4 同口径。
- D-1：认可。`[team]` 未知键闸门确实在 `build_team_budget`；实现只把字面量抽成 `_TEAM_KEYS` 加一个词，预算解析代码零改动，且 `max_members` / `maxTokens` / `presets` 仍在 CLI 上以 `CONFIG_UNKNOWN_KEY` 失败、不建日志。
- D-2：认可。实测 `idle` 成员被取消/超时收尾后 `session/end.stop_reason == "MODEL_COMPLETED"`（= 最后一轮 `turn/end` 的词），`ABORTED` 未出现；「恰 1 条收尾 + 词不变 + 与 `team_stop` 同形」三条都能钉住任务卡点名的两种坏法（变异 M3 见验收报告 §5）。
- 判据 ↔ 规格覆盖缺口（不影响本判）：
  1. 「死线与消息**同时**到达」这条竞态（design §3.3 的「消息优先」）没有任何判据能确定性复现——只能证明「先于死线 0.4 s 的消息不丢」与「代码里取件在死线判定之前」。列为**已知不可确定性验证**的边界，不判 FAIL。
  2. 回收后「读面无法区分被回收与自己结束」是任务卡的明示取舍（不验），未新增读面键与词。

## Attention（交付前证据审计）

- **门禁读数（原文，退出码全 0）**：见 U7 行与 `evidence/g1-format.log` … `evidence/g6-report.log`。全量 `1687 passed, 29 skipped in 813.45s`，`TOTAL 9391 530 94.36%`。
- **规格结构**：`openspec validate agent-team-idle-reclaim --strict` → valid（0）。全仓 `openspec validate --all --strict` 在新树是 `23 passed / 30 failed`、基线树是 `22 passed / 30 failed`——多出来的那 1 个 passed 就是本 change，**没有新增失败项**；30 个失败是仓里既有欠账（如 `app-auto-update`），不属本 change。
- **归档检查**：`UV_FROZEN=1 scripts/check-change.sh agent-team-idle-reclaim` → **退出码 1**，原因是 UAT 表当时未填判决 + `tasks.md` 的 4.4 / 5.1 / 5.2 三个复选框未勾。本文件填完后前一条应消失；后一条只有实现者补做 `code-review` 两轴与勾选后才可能变绿，本轮**只报不勾**。
- **真实端点**：已由本轮补做（U8），`evidence/u8-real.json`。
- **变异**：本轮独立重跑 3/3，读数见 验收报告 §5 的「独立复核」一节；M2 打红既有反例 `test_team_idle_reclaim` 之外的 BL-05 用例已复现。
- **契约缺口**：D-1 / D-2 已由人裁定并复核通过（见「判词」）。
