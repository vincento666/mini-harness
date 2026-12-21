# BL-03「成员空闲超时回收」独立验收报告

**执行**：测试工程师（独立会话 `agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a`）；**判决**：同一人独立判决；实现者（`agv2_dc7d3d02…`）未参与执行或判决。
**日期**：2026-12-22。**只读**：未改产品代码、未提交、未推送；所有跑动都在 `/tmp` 的临时 worktree 里做。

## 0. 三态结论

**PASS**（附 1 条不阻塞发现 F1 + 3 条提示 F2–F4，见 §7）。UAT 判词按骨架口径为 **PASS WITH FINDINGS**（`agent-team-idle-reclaim-uat.md`）。

| 任务卡判点 | 结论 | 一句话证据 |
|---|---|---|
| 1. 5 个 patch 按序 apply == `8b0373c` | PASS | 两边树对象同为 `8f2d4cc…`，`git diff` 为空 |
| 2. 默认 0 = 关闭（3 s 静默，与基线一致） | PASS | 新树/基线树各 70 次采样：无 `session/end`、`last_seq` 不变、日志 6949 B 两边相同 |
| 3. 超时回收（配 1 s） | PASS | 1.033 s 收尾、`session/end` 1 条、词 `MODEL_COMPLETED`、额度归零、`children` 空、宿主文件零改动 |
| 4. 优先级（消息先到 / 取消先到） | PASS | 0.4 s 的消息开新轮且不回收；取消 0.021 s 收尾（`N=5` 也不等） |
| 5. 配置域 | PASS | bool/负数/字符串 → `CONFIG_INVALID_VALUE`（退出码 2、不建日志）；`max_members`/`presets` 仍 `CONFIG_UNKNOWN_KEY` |
| 6. 变异 3/3 + M2 打红既有反例 | PASS | M1 2F、M2 3F（含 BL-05 既有反例）、M3 38F；还原后 `git status` 空 |
| 7. 真实端点自测 | PASS | DeepSeek `deepseek-chat` 真跑一轮（`收到`，in=231 / cache=5120），空闲 2.03 s 后按配置回收 |
| 8. UAT U1–U7 填表判决 | PASS | 见 `agent-team-idle-reclaim-uat.md`（含 U1b 额度与 U8 真实端点补充场次） |
| 9. 门禁复跑 | PASS | 四道全 0；`TOTAL 9391 530 94.36%`；`openspec validate … --strict` valid；`check-change.sh` **红（预期内，只报不勾）** |

## 1. 环境与复现

- 基线：`git ls-remote origin` → `change/agent-team-cancel-propagation = 7b8e3ebea3cf…`、`change/agent-team-idle-reclaim = 8b0373c07dc7…`（与任务卡给的两个 SHA 一致；开发分支实际**已在远端**，MANIFEST 写「未推送」与远端实况不符，属提示项）。
- 复现步骤（全部只读）：

```bash
git fetch origin change/agent-team-cancel-propagation change/agent-team-idle-reclaim
git worktree add --detach /tmp/bl03-apply 7b8e3eb
cd /tmp/bl03-apply && git am /trae/shared/agv2_dc7d…/bl03-idle-reclaim-20261222/patches/000*.patch
# 基线对照树与变异树
git worktree add --detach /tmp/bl03-base 7b8e3eb
git worktree add --detach /tmp/bl03-mut  8b0373c
```

- 依赖：`UV_FROZEN=1 uv sync --frozen`（三棵树各一份；与 MANIFEST 记的沙箱偏差一致：不带 `--frozen` 会重解析依赖）。
- 探针：自写 `/tmp/qa/qa_probe.py`（副本 `evidence/qa_probe.py.txt`），只读会话 `jsonl`、`GET /sessions`、`DelegationState`、`HostState.children`，断言不复用实现者的 `tests/test_team_idle_reclaim.py`。
- 共享盘产物 `SHA256SUMS`：**23/23** 个文件全部 `OK`。

## 2. 判点 1：patch 序列与开发 HEAD 一致

```
$ (in /tmp/bl03-apply) git rev-list --count 7b8e3eb..HEAD      → 5
$ git rev-parse HEAD                                            → 2096f0b2b784c50336e7e1ecd0ae82f8df879555
$ git rev-parse HEAD^{tree}                                     → 8f2d4cc13c0f201f6c83dcf8c244bfac6bbfaa93
$ git rev-parse 8b0373c^{tree}                                  → 8f2d4cc13c0f201f6c83dcf8c244bfac6bbfaa93
$ git diff --name-status HEAD 8b0373c                           → （空）
```

树对象同值 + 全仓 diff 为空 = **内容逐字节一致**（提交 SHA 不同是 `git am` 重写了 committer，属正常）。改动面：

```
A docs/verification/agent-team-idle-reclaim-{mutation,uat}.md
A openspec/changes/agent-team-idle-reclaim/{proposal,design,tasks,verification-contract}.md
A openspec/changes/agent-team-idle-reclaim/specs/{config-layering,subagent-delegation}/spec.md
M src/mini_harness/config/__init__.py  M src/mini_harness/config/assembly.py
M src/mini_harness/loop/settings.py    M src/mini_harness/loop/turn_loop.py
M src/mini_harness/session/assembly.py A tests/test_team_idle_reclaim.py
```

白名单核查：`session/host.py`、`tools/**`、`events/**`、`cli/host.py`、`components.py`、`pyproject.toml`、`uv.lock` **均未改动**（`git diff --name-only 7b8e3eb HEAD | grep …` 无命中）。

D-1 复核：`build_team_budget` 的唯一改动是 `set(raw) - {"budget","enabled"}` → `set(raw) - _TEAM_KEYS`（加注释与 `_TEAM_KEYS` 定义），预算解析代码 0 行改动。

## 3. 判点 2：默认 0 = 关闭（含基线对照）

同一探针在两棵树上各跑一次「不写该键 + 3.5 s 静默窗口、50 ms 采样」：

| 读数 | 新树（`8b0373c`） | 基线树（`7b8e3eb`） |
|---|---|---|
| `SessionSettings.team_idle_seconds` | `0.0` | 字段不存在 |
| 采样次数 | 70 | 70 |
| `last_seq` 变化 | 否（恒 7） | 否（恒 7） |
| `session/end` | 无 | 无 |
| 日志字节 | 6949 B，窗口前后**全等** | 6949 B，窗口前后**全等** |
| 条目 / `GET /sessions` | 仍在 / `idle` | 仍在 / `idle` |
| `delegation.active` | 1 | 1 |

两棵树跑出的成员日志再做一次**归一化逐条比对**（抹掉 `session_id`、时间戳、临时 `fixture` 路径）：事件类型序列逐条相同（9 条：`session/start, turn/start, step/start, context/assembled, model/request, model/response, step/end, turn/end`），唯一差异是 `fixture` 的临时路径。→ **默认态与基线逐点等价**。

## 4. 判点 3–4：回收、额度与优先级

**U1（`idle_timeout_seconds = 1.0`）**：成员 `idle` 后 **1.033 s** 条目消失（预算 5N = 5 s）；子日志 9 条、末条 `session/end`、payload `{"steps":1,"stop_reason":"MODEL_COMPLETED"}` 且**恰 1 条**；`GET /sessions` → `ended`；`delegation.active=0`、`member_tasks=[]`、roster `children=[]`；Lead 的 agent 来源 `user/message` **1 条**；`team_idle` 不出现在任何 payload。

**U1b（额度面）**：`MAX_MEMBERS = 8`，一次派 8 名 → 全 `OK`，第 9 名 `ACTIVATION_LIMIT_REACHED`（`每个父会话最多 8 个活跃子代理，第 9 个被拒绝`）；8 名在 **0.71 s** 内全部回收，`active` 8 → 0、`member_tasks=[]`；回收后再派 → `OK`。

**U3（消息先于死线，`N = 1.0`，0.4 s 发消息）**：`send_message` → `OK`；0.419 s 开新轮（`turn/start` 1→2），该刻**无** `session/end`、条目仍在；第二轮跑完末条仍是 `turn/end`（没被回收）。

**U5（取消优先）**：① `N = 0.05`、② `N = 5.0`，`idle` 时置取消位：两场都是 **0.021 s** 收尾（②远早于 5 s 的死线）；`session/end` **恰 1 条**；词 `MODEL_COMPLETED` == 末轮 `turn/end` 词；与同配置下走 `team_stop` 的对照成员 `session/end` **逐字段同形**（`{"steps":1,"stop_reason":"MODEL_COMPLETED"}`）。

**D-2 复核**：`ABORTED` 在两场都没出现（包括 `N=0.05` 的「取消与死线几乎同时」）；实现者「`idle` 成员没有在跑的轮可打断，词只能沿用最后一轮」的实测结论**复现**。

**宿主不参与**：`session/host.py` 零改动；且 M1 变异（成员侧忽略 `timeout`）下成员永不收尾、无任何宿主侧兜底，反证没有后台定时器。

## 5. 变异复核（自己重跑 3/3）

做法：在 `/tmp/bl03-mut`（`8b0373c` 树）逐条改坏实现 → 跑**全量** `pytest -q -p no:cacheprovider` → `git checkout` 还原 → `git status --short` 为空。日志 `evidence/mut-{M1,M2,M3}.log`、汇总 `evidence/mutation-summary.json`。

| # | 改法（本轮实际执行的 diff） | 全量读数 | 变红的关键用例 | 判定 |
|---|---|---|---|---|
| M1 | `deadline = None if timeout <= 0 else time.monotonic() + timeout` → `deadline = None`（`loop/turn_loop.py`） | `2 failed, 1685 passed, 29 skipped in 802.31 s` | I1 `test_the_idle_timeout_reclaims_the_member_and_returns_the_quota`、I4 `test_the_reclaim_reuses_the_last_turn_stop_reason` | 被杀 |
| M2 | `build_team_idle_timeout` 的 `return 0.0` → `0.5`、`raw.get(…, 0.0)` → `0.5`（`config/assembly.py`） | `3 failed, 1684 passed, 29 skipped in 800.63 s` | I2 `test_the_default_zero_keeps_the_member_idle`、I6 `test_the_idle_timeout_config_domain`、**既有 BL-05 反例** `test_team_cancel_propagation.py::test_cancelling_an_idle_root_leaves_its_idle_member_alone`（`assert '513b…' in {}`） | 被杀 |
| M3 | 在 `run_session_env` 的 `if message is None:` 之前插 `end_session(stop_reason="IDLE_TIMEOUT")`（二次收尾 + 专用词） | `38 failed, 1649 passed, 29 skipped in 784.78 s` | I3 `test_a_message_before_the_deadline_opens_a_new_turn`、I4（`assert 2 == 1`）、I5a、I5b（各 `assert 2 == 1`）、`test_vocabulary_reachability.py::test_every_stop_reason_is_reachable`（词表多出 `IDLE_TIMEOUT`），另有 `test_subagent.py` 的 `assert 'IDLE_TIMEOUT' == 'ABORTED'` 等 33 条 | 被杀 |

**「M2 是否真能打红既有反例」= 是**：`test_cancelling_an_idle_root_leaves_its_idle_member_alone` 在 M2 下变红，失败点正是「默认值不是 0，`idle` 成员被收走、条目不在 `children` 里」。这条既有反例确实给「默认关」上了第二把锁。

**与实现者记录的差异（不影响结论）**：M3 本轮 `38 failed / 1649 passed`，实现者记 `37 failed / 1650 passed`——多出的一条是 I3。原因可解释：无条件在 `if message is None:` 之前插 `end_session` 时，「消息已到」的那一支也会先写一条 `session/end`，于是 I3 的「此刻无 `session/end`」跟着红；说明两轮的 M3 插点不完全等价，但都被大量判据杀死。M1、M2 的失败/通过计数与实现者完全相同（耗时不同，本机分别为 802.31 s / 800.63 s）。

还原确认：三轮跑完 `git status --short` 均为空（脚本每次 `git status` 输出 `''`）；还原后代码树仍是 `8b0373c` 的内容（另跑门禁即 §6 的同一棵树）。

## 6. 门禁复跑（原始读数，退出码全 0）

| 门 | 命令 | 读数 |
|---|---|---|
| 格式 | `ruff format --check src tests` | `173 files already formatted` |
| 风格 | `ruff check src tests` | `All checks passed!` |
| 类型 | `mypy --strict src` | `Success: no issues found in 62 source files` |
| 测试 | `coverage run -m pytest -q` | `1687 passed, 29 skipped in 813.45s (0:13:33)` |
| 覆盖率 | `coverage combine` → `coverage report --fail-under=94 --show-missing` | `Combined 396 files, skipped 202`；`TOTAL 9391 530 94.36%` |
| 规格 | `openspec validate agent-team-idle-reclaim --strict` | `Change 'agent-team-idle-reclaim' is valid` |
| 判据文件 | `pytest tests/test_team_idle_reclaim.py -q` | `9 passed in 4.47s` |
| 归档检查 | `UV_FROZEN=1 scripts/check-change.sh agent-team-idle-reclaim` | **exit 1**：`UAT 表没有判决` + `tasks 还有未勾项：4.4 / 5.1 / 5.2`；`lessons 校验通过`、`依赖方向校验通过`、`Change … is valid` 三段都过 |

补充：`openspec validate --all --strict` 在新树 `23 passed / 30 failed`、基线树 `22 passed / 30 failed`——多的那 1 个 passed 就是本 change，**没有新增失败**；30 条失败是仓里既有欠账（如 `app-auto-update`），与本 change 无关。

## 7. 发现（F1 需记账，F2–F4 只提示）

- **F1（低，文档读数）**：MANIFEST §6 与 design §9 的**逐文件**改动行数与最终树不符——写 `config/assembly.py +19/−1`、`loop/settings.py +3`、`tests +354`，最终树实测 `+18/−1`、`+2`、`+356`；总数 `396 + / 4 − = 400 行 / 6 文件` 两边一致，**规模结论成立**，只有明细不准（那组数字更接近中间提交 `fa0191f`，但 `tests` 也对不上 `fa0191f` 的 363）。建议实现者按最终树回填一次，避免归档后有人引用错数。
- **F2（提示，交付叙述）**：MANIFEST 写交付分支「未推送」，但 `git ls-remote` 显示 `change/agent-team-idle-reclaim` 已在远端且 head 正是 `8b0373c`；不影响验收（本次正是从远端拿的对象）。
- **F3（提示，流程门）**：`check-change.sh` 仍红，三处都是实现者侧待办（`code-review` 两轴 + 勾 4.4、补 5.1 真实端点结论、勾 5.2 UAT）；本轮**只报不勾**。填好的 UAT 表见本目录同名文件，可直接摘进 change 分支。
- **F4（提示，补丁洁净度）**：`git am` 应用 `0001` 时有两条空白警告（`design.md` 行尾空格、文末多一个空行）。树内容与开发 HEAD 一致，`ruff` 不扫 `docs/`，无功能影响。

## 8. 没验到的项

1. **「死线与消息同时到达」的竞态**（design §3.3 的「消息优先」）：无法确定性复现；只证明了「提前 0.4 s 的消息不丢」与「代码里取件先于死线判定」，没有同刻竞态的证据。
2. **平台**：只在 Linux（Python 3.13.5，5 核）跑；Windows / macOS 的 `asyncio.sleep` 精度与 `1 s ≈ 1.03 s` 这类读数未复核；三端 CI `gates` 未跑（本会话不推分支、不开 PR）。
3. **`code-review` 两轴**：不在本任务范围，未做（4.4 因此仍红）。
4. **provider 覆盖面**：真实端点只跑了 DeepSeek（`deepseek-chat`）；OpenRouter 未跑（环境里有 key，但没再耗一次配额）。
5. **压力面**：并发只到 8 名成员一次（额度上限）；更大规模、成员与普通 subagent 混跑、`[team.budget]` 熔断与空闲上限同时触发这几条只由既有判据覆盖，未单独造场。
6. **回收后读面区分**：任务卡明示不区分「被回收」与「自己结束」，本轮按约定不验。

## 9. 证据清单与本地产物

- 判决表（六列，可直接摘进 change 分支）：`agent-team-idle-reclaim-uat.md`
- 原始证据：`evidence/`（`u1-reclaim.json`、`u1b-quota.json`、`u2-default-{new,base}.json`、`u3-message.json`、`u5a-cancel-tiny.json`、`u5b-cancel-long.json`、`u8-real.json`、`domain.json`、`g1…g6` 门禁原文、`mut-M1..M3.log`、`mutation-summary.json`、`check-change.log`、`qa_probe.py.txt`）
- 复现探针：`evidence/qa_probe.py.txt`（`scenario ∈ reclaim | default-off | message | cancel | domain | real | quota`，`--tree` 指到对应 worktree 即可）
- 只读声明：仓库 `main` 与既有工作分支未动，未提交、未推送；`/tmp/bl03-{apply,base,mut}` 为临时 worktree（验收结束后可 `git worktree remove` 回收），本目录是唯一留存产物。
