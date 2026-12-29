# agent-team-idle-reclaim：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。分支 `change/agent-team-idle-reclaim`（自 `exp/agent-team-0.1.5@7b8e3eb` 切出），三个提交：`dc98bcb`（propose 文档）/ `1991fbc`（判据）/ `fa0191f`（实现）。

## 0. 落码之前（不进代码）

- [x] 0.1 基线核实：`7b8e3eb` = `origin/change/agent-team-cancel-propagation`（BL-05）的 head（`git ls-remote --heads` 核过）；自 `main@dd45448` 切出的工作分支上 `git status --short` 为空，`git checkout -b change/agent-team-idle-reclaim 7b8e3eb` 起分支；`scripts/branch-inventory.sh` 记下 **19 个未归档 change**（本 change 之前既有账，不处置）。
- [x] 0.2 现状测量（design §2）：读 `loop/turn_loop.py:2024-2038` / `:2063` / `:2082-2114`、`loop/settings.py:154-160`、`tools/subagent.py:156-170` / `:352-360`、`session/host.py:596-610`、`config/assembly.py:229-270`、`session/assembly.py:365-372` / `:499-527`；**实跑 probe**（`/tmp/probe_idle_cancel.py`）确认 `idle` 成员被置取消位后 `session/end.stop_reason == "MODEL_COMPLETED"`（最后一轮的词），不是 `ABORTED` → 契约缺口 D-2。
- [x] 0.3 口径与冲突记录（design §6 / §7）：与 `subagent-delegation` 三条既有 Requirement、`config-layering` 的 `[team]` 键表逐条核对；**D-1**（`[team]` 未知键闸门住在 `build_team_budget` 的 `:253`，新键必须在那张字面量里登记）与 **D-2**（I5 的 `ABORTED` 与实测矛盾）写进 design §7，按实测语义实施并上报人裁。

## 1. 配置面（seam ② 的装配期）

- [x] 1.1 I6：`build_team_idle_timeout` 取值域（缺省 / 缺键 → `0.0`；`0` / `0.5` / `2` 接受且整数读成浮点；`-1` / `true` / `"1"` / `[1]` → `CONFIG_INVALID_VALUE`）；`[team] idle_timeout_seconds` 被闸门接受、`[team] max_members = 2` / `maxTokens` / `presets` 仍 `CONFIG_UNKNOWN_KEY`；负数配置在会话开始前失败且不建日志。先红（`ImportError: cannot import name 'build_team_idle_timeout'`）→ 转绿
- [x] 1.2 `config/assembly.py` 新增 `build_team_idle_timeout`；`[team]` 的已知键抽成 `_TEAM_KEYS` 并加上 `idle_timeout_seconds`（D-1，只动字面量）。
- [x] 1.3 `loop/settings.py` 新增 `team_idle_seconds: float = 0.0`；`session/assembly.py` 的装配点调用新 builder 并填进 `SessionSettings`；`config/__init__.py` 导出。

## 2. 等待面（seam ⑦ 的成员等待）

- [x] 2.1 I1：配了 `idle_timeout_seconds = N`、成员收尾后不再发消息 → ≤5N 内子日志末条 `session/end`、`GET /sessions` 为 `ended`、`children` 不含它、`delegation.active == 0`、`member_tasks == {}`、Lead 恰 1 条 agent 来源 `user/message`。先红 → 转绿
- [x] 2.2 I2：默认（不写该键）→ 10N（3 s）静默窗口内仍 `idle`、`last_seq` 不变、无 `session/end`、日志字节全等、条目仍在。先绿（基线行为），变异 M2 后变红（见 `-mutation.md`）
- [x] 2.3 I3：超时前收到消息 → `turn/start` 计数 +1、此刻无 `session/end`、条目仍在。先红 → 转绿
- [x] 2.4 I4 / I5：回收终态词 == 最后一轮 `turn/end.stop_reason`、`session/end` 键集合 `["steps","stop_reason"]`、全事件在词表内且无 `team/*`；`N` 极小与 `N = 5 s` 两场都证明取消优先（1 s 内收尾）且 `session/end` 恰 1 条。先红 → 转绿
- [x] 2.5 `loop/turn_loop.py`：`wait_team_message` 加 `timeout` 与单调时钟死线（`<= 0` 不建死线、取件先于死线、取消先于两者）；`:2085` 传 `env.settings.team_idle_seconds`。

## 3. 形状与不回归

- [x] 3.1 I7：根 `session/start` 键集合 == `ROOT_START_KEYS`；`team_idle_seconds` 不出现在任何记录的 payload。
- [x] 3.2 既有 Team / 配置判据不回归：`pytest tests/test_team_budget.py tests/test_team_messaging.py tests/test_team_cancel_propagation.py tests/test_team_restart_semantics.py tests/test_team_policy_roster.py tests/test_config_layering.py tests/test_cli_config.py tests/test_team_idle_reclaim.py -q` → `129 passed in 58.93s`

## 4. 门禁与规格

- [x] 4.1 `ruff format --diff src tests` → `173 files already formatted`（退出码 0）；`ruff check src tests` → `All checks passed!`；`mypy --strict src` → `Success: no issues found in 62 source files`
- [x] 4.2 `coverage erase` → `coverage run -m pytest -q` → `1687 passed, 29 skipped in 836.29s`（退出码 0）→ `coverage combine --keep`（`Combined 396 files`）→ `coverage report --fail-under=94` 退出码 0，`TOTAL 9393 条语句 / 530 未覆盖 / 94.36%`（地板 94；基线 1678 passed / 94.37%）。本读数是 code-review 三条收口（B1 / A1 / A2）之后的最终树读数
- [x] 4.3 `openspec validate agent-team-idle-reclaim --strict` → `Change 'agent-team-idle-reclaim' is valid`
- [x] 4.4 `code-review` 两轴（Standards / Spec）与 `scripts/check-change.sh agent-team-idle-reclaim`：**已由 review 会话勾选并判 PASS**（判决与证据在 `docs/verification/agent-team-idle-reclaim-code-review.md`；那次勾选原落在 review 会话自己的分支上，本行是把勾选合回 change 分支）。随之落地的三条收口：**B1**（`build_team_idle_timeout` 加 `math.isfinite`，`nan` / `inf` / `-inf` 一律 `CONFIG_INVALID_VALUE` 且不建日志，判据补进 I6 与「失败在会话开始前」那条）；**A2**（BL-05 delta `specs/host-api/spec.md` 的 `ABORTED` 收尾限定成「正在跑一轮的成员」，并注明 `idle` 成员沿用最后一轮词）；**A1**（design §8 的坏法表把「死线判定放到取件之前」改成「无判据，靠审阅 + UAT 缺口记录」）。

## 5. 收尾（change 末尾固定四项）

- [x] 5.1 真实端点验收：**已由独立验收会话补做**（UAT 场次 U8）——`[team] idle_timeout_seconds = 2.0`，DeepSeek `deepseek-chat`（显式 `--proxy http://127.0.0.1:18080`）真回「收到」（`usage.input_tokens=231`、`cache_read_tokens=5120`、`error/model` 0 条）；从真实 `idle` 到回收**实测 2.03 s**（配置 2.0）、`session/end` 恰 1 条且 `stop_reason == MODEL_COMPLETED`（= 末轮 `turn/end` 词）、`GET /sessions` 为 `ended`、`delegation.active = 0`、Lead 通知 1 条。证据 `evidence/u8-real.json`（`/trae/shared/agv2_f0ca96fb…/bl03-qa-20261222/`）。注：实现沙箱无密钥、直连超时，故由验收方经代理跑，不属实现者自证。
- [x] 5.2 UAT 验收：**独立代理（测试工程师 `agv2_f0ca96fb…`，2026-12-22）跑并判：总判 `PASS WITH FINDINGS`，U1–U8 共 8 场全 PASS，无 FAIL / BLOCKED**。观察表已摘进 `docs/verification/agent-team-idle-reclaim-uat.md`；三处与实现者叙述的差异（① 逐文件行数明细 → 已按 F1 修正；② U2 的等价改成跨树归一化比对；③ 真实端点由验收方补做）都不改变结论；两条覆盖缺口（「死线与消息同时到达」不可确定性复现；「读面不区分回收与自结束」是明示取舍）判为不影响。
- [x] 5.3 变异测试一轮：**3/3 全杀，存活 0**（忽略 `timeout` → I1/I4 红；默认值改成正数 → I2/I6 + BL-05 既有反例红；超时写专用词 + 二次收尾 → I4/I5a/I5b + 词表可达性红）。记录 `docs/verification/agent-team-idle-reclaim-mutation.md`；三轮均 `git checkout --` 还原，还原后最终树全量 `1687 passed`、`TOTAL 94.36%`。
- [x] 5.4 Learning Gate：`NO-PROMOTION`（收件箱 15/15 已到顶）。两条判断类候选（「默认关机制先找既有默认态反例」与本沙箱 `--basetemp` 不可用的环境事实）留在 `-mutation.md` 的 Learning Gate 一节。
