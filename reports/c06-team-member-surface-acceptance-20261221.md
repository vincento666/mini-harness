# C-06 `team-member-surface` 独立验收报告

**结论：PASS（判据 1/2/3/5/6 全过，4 的「idle 成员」前置不可达只跑到 running 等价面）**。
**合并门禁未满足**：`docs/verification/team-member-surface-uat.md` 的观察表 5 行仍为空（tasks 4.2 未勾），按流程该 change 不得归档、不得合入 `main`。

- **验收人**：测试工程师（独立上下文，未参与实现）
- **日期**：2026-12-21
- **被测 head**：`bc986377dbac4e2a0d07b2039d22e743948dc06e`（`change/team-member-surface`，6 提交，自 `cc33c628a4042aa4bb7c9a32eea865102be7317a`）
- **基线**：`cc33c62`（`change/subagent-live-entry-shape`）
- **只读**：未推、未合、未改产品代码；工作仓库 `/workspace/mini-harness-ymkxu0nb` 仍在 `trae/agent-305b297f11ef53b7@dd45448`，`git status` 为空

## 0. head 复现

远端已有该 head，未使用共享盘的 6 枚重建 patch（仅校验和归档核对）：

```
$ git ls-remote origin 'refs/heads/change/team-member-surface' 'refs/heads/change/subagent-live-entry-shape'
bc986377dbac4e2a0d07b2039d22e743948dc06e	refs/heads/change/team-member-surface
cc33c628a4042aa4bb7c9a32eea865102be7317a	refs/heads/change/subagent-live-entry-shape

$ sha256sum -c SHA256SUMS        # c06-member-surface-20261221/
0001..0006 六个 patch + MANIFEST.md：全部 OK
```

独立 clone 到 `/tmp/c06v` 检出 `bc98637`（工作树干净），基线建在 `/tmp/c06base`（`git worktree add cc33c62`）。两边各自 `uv sync --frozen` 建独立 venv，互不污染。

提交链：`f802144` → `647deb8` → `2a939ca` → `caae914` → `c5f0105` → `bc98637`。改动面 11 文件 / +831 −7，与 MANIFEST 的 `git diff --stat` 一致。

## 1. 逐条判据结论

| # | 判据 | 结论 | 证据（measured） |
| --- | --- | --- | --- |
| 1 | `[team]` 未启用时普通 subagent 与基线逐帧等价、既有判据零改动 | **PASS** | 差分黑盒：同一 fixture / 同一脚本分别在 `cc33c62` 与 `bc98637` 上跑，两次观测 JSON `diff` 退出 0（逐字节相同）；父 SSE 16 帧记录序列 + 末帧 `stream/end` 的类型与 payload 键集完全一致；测试面 1602 → 1611（+9 新增、0 修改，删除行只有 2 行 import 与实现内函数签名/docstring） |
| 2 | 三态派生可复算、宿主与壳同值、`idle` 期间 `turns`/`last_seq` 不增且条目仍在 | **PASS（函数级 + running/ended 端到端）**；`idle` 的壳侧数值未实测 | 20 次连续查询：`view()["status"]`、`roster_of()`、`derive_member_status()`、以及我另写的独立末条复算四者恒为 `idle`；日志逐字节不变、`last_seq` 仍 2、`turns` 仍 1、条目仍在 `state.children`；追加 `turn/start` 后回 `running`（谓词是「末条」）；`session/end` 后 `child_finished` 摘条目、索引 `ended`、合并列表只剩一条 `ended` |
| 3 | 超 `maxMembers` 是显式结果词，不抛异常、不静默截断 | **PASS** | 真实并发：8 个活子代理（阻塞 provider 挂住）→ `delegation.active == 8`、8 份子日志；第 9 个 → `activation_limit`、detail「每个父会话最多 8 个活跃子代理，第 9 个被拒绝」、异常 false、子日志仍 8 份、`active` 仍 8（未多扣、未截断）；工具层既有判据映射为 `ACTIVATION_LIMIT_REACHED` |
| 4 | 取消一个 `idle` 成员：202 + 子日志尾 `session/end(ABORTED)` + 列表无 `running` 残留 | **PASS（running 成员等价面）**；`idle` 前置不可达，未验证 | 黑盒：取消运行中的子会话 → `202`、`{"cancelled": true}`、子日志尾 `session/end / stop_reason=ABORTED`、列表该 id 仅 1 条且 `ended`、`running` 残留 0；函数级：对 `idle` 条目 `cancel_child` 返回 `True`（走 202 分支）且不写任何记录，ABORTED 尾需运行时消费者，C-06 无该消费者 |
| 5 | `protocol: 1`；`GET /sessions` 键集变化为加法或零 | **PASS（零变化）** | `/health`：`protocol=1`、`features=["chunks","delta"]`、`capabilities` 五键；`GET /sessions` 与 `GET /sessions/{id}` 均恰为十键（`created_at/depth/last_seq/parent_session_id/parent_tool_call_id/session_id/status/title/turns/workspace`），无 `name`/`preset`/`roster_root`；与基线观测 diff 为空 |
| 6 | 六道门禁复跑 | **PASS** | 见 §2，六项退出码全 0 |

### 判据 1 的差分细节

```
$ diff -u status_base2.json status_head2.json ; echo $?     → 0
$ diff -u cancel_base.json cancel_head.json ; echo $?       → 0
```

- 子会话状态采样 22 次：基线 `running × 21 → ended`，被测 `running × 21 → ended`（同样序列；`idle` 两端都不出现，见 §3 的未验证项）
- 父 `tool/result`：`payload` 键集 `content/outcome/step_id/subagent/tool_call_id`、`receipt` 键集 8 项、`status=ok`、`stop_reason=MODEL_COMPLETED`、`turns=1`、`receipt=1`，content 文本（子 id 归一）逐字相同
- 仓库里根本不存在 `[team]` 配置面：`grep -rn "\[team\]\|team_" src/mini_harness` 无命中 → 判据 1 的「未启用」是唯一状态，等价性即「不取名时行为不变」

## 2. 六道门禁（`bc98637`，`uv run --frozen`）

| 门禁 | 命令 | 结果 |
| --- | --- | --- |
| 格式 | `ruff format --diff src tests` | `165 files already formatted`，退出 0 |
| 风格 | `ruff check src tests` | `All checks passed!`，退出 0 |
| 类型 | `mypy --strict src` | `Success: no issues found in 61 source files`，退出 0 |
| 测试 | `coverage erase` → `coverage run -m pytest -q` → `combine` | `1582 passed, 29 skipped in 767.81s`，退出 0 |
| 覆盖率 | `coverage report --fail-under=94.2 --show-missing` | `TOTAL 8819 508 94.24%`，退出 0；`session/host.py` 92.03%、`session/delegation.py` 100.00% |
| 规格 | `npx -y @fission-ai/openspec@2.4.1 validate team-member-surface --strict` | `Change 'team-member-surface' is valid`，退出 0 |

> 环境备注（非缺陷）：沙箱里裸 `uv run` 会尝试重解依赖并因镜像缺 `aiohttp 3.14.5` 失败；`uv sync --frozen` + `uv run --frozen` 正常。开发记录里的门禁数字 `1582 passed / 94.24%` 与本次复跑逐项吻合。

## 3. Miss 清单（未验证 / 不可达，均不计为失败，但不得读成「跑过了」）

1. **判据 2 的 `idle` 壳侧值**：one-shot 子会话在 `turn/end` 与 `session/end` 之间没有 await，端到端 `idle` 无生产者（spec 与 design §4/§7 已明文声明）。因此「宿主与壳同值」在 `idle` 上只有两层证据：函数级同值（本次实测）＋ 代码路径同一（`_list_sessions` / `_get_session` 都调 `child.view()`）。端到端可观察的是 `running` / `ended`，二者实测一致。
2. **判据 4 的 `idle` 前置**：不存在「活着的 idle 成员」，实测对象是运行中的子会话。取消 `idle` 条目的函数级行为（返回 True、不写记录）已验证，但「ABORTED 收尾」依赖运行时消费者，C-10 之前无法产生。
3. **命名成员半转 C-10、未验证**（按已裁边界不计失败）：`name` / `preset` 在端点上没有生产者（白名单无 `tools/subagent.py`、无 `team_spawn`）。挡住的还有：`DefaultSubagentPolicy.spawn` 根本不接收 `name`，宿主 `on_child_started` 也不传——所以「带名字的成员」不仅 UAT 不可达，真实端点同样不可达。
4. **UAT 观察表空白**：`team-member-surface-uat.md` 五场次判决列全空、tasks 4.2 未勾 → 归档/合并门禁未满足。我作为独立代理实测到了 U1（`running→ended`）、U2、U4（第 9 个拒绝、额度同源）、U5 的可观察值（见 §1/§4），但按「不改仓库状态」的指令没有回填该文件；U3 与 U1 的 `idle`、U4 的「7 普通 + 2 成员」在 C-06 不可达。
5. **真实端点只核对了证据文档，未复跑**：本环境无 provider 密钥，`team-member-surface-real-endpoint.md` 的 R1–R6 是文档级核对。覆盖到的判据：`running → ended`（R1/R2）、十键且无成员字段（R4）、`protocol=1` + `features` 两项 + `capabilities` 五键（R5）、子会话标题收尾前后一致（R6）。**未覆盖 `idle`**（文档自述，与 §3.1 同因）。这半属于「核对已有证据是否覆盖」，结论是「覆盖了任务书点名的三项」。
6. **变异测试未重跑**：`team-member-surface-mutation.md` 是开发自述（6 个种子全杀）。重跑变异必须改产品代码，越出本轮只读边界；本轮只核对了它的判据口径（M1/M5 会同时打红两条用例，与用例设计一致）。
7. **4.5 归档 sync 未做**：属 change 收尾动作，不在 apply 范围；不构成本轮判据失败，但同样是合并前置。

## 4. 观察与风险（不改判，供 C-10 / 评审接手）

1. **重名失败在调用链上被丢弃**：`register_child_started` 现在返回 `bool`，但唯一产品调用点 `on_child_started`（`src/mini_harness/session/host.py`）在函数体里直接丢弃返回值，`DelegationState.on_child_started` 的类型也是 `-> None`，`spawn` 里还有 `contextlib.suppress(Exception)`。design F3 说「调用方把它变成自己的结果词」，但**当前没有把结果送回调用方的通道**。C-10 接名字时若只传 `name=`，重名场景会变成「子会话照跑、不进 roster、不可取消」的静默半登记——需要 C-10 先加通道（改回调签名或把查重前移到 `spawn`）。证据：`host.py` 的 `on_child_started` 定义；`delegation.py` 的 `started(child_env, ...)` 调用。
2. **`MAX_MEMBERS` 没有产品消费者**：它只在 `tests/test_subagent.py` 与注释里被引用，真正的闸门是 `DefaultSubagentPolicy.max_active`（默认取 `MAX_ACTIVE_SUBAGENTS`）。「同源」靠别名成立（spec 的「改 `MAX_ACTIVE_SUBAGENTS` 时两者一起变」成立），但 `maxMembers` 至今是声明值而非被读取的配置——F4 的取舍（不新增配置项）被如实执行。
3. **收尾竞态读 `running`**：末条已是 `session/end` 而活条目尚未摘掉时读到 `running`（design §4 已声明「不承诺这一瞬」）。本次实测确认该行为，且既有用例 `test_a_member_view_reports_running_then_idle_then_ended` 把它钉成了判据。
4. **`GET /sessions` 每次多一次日志尾读**：与 `live_turns` 同价，成员数多时是 O(成员数) 次 `read_events`（design §7 已知代价 2），C-11 的 16 人面板需先做批量投影。

## 5. 可复核命令与产物

关键命令（全部在独立 clone 内执行，未触工作仓库）：

```bash
git ls-remote origin 'refs/heads/change/team-member-surface'
git clone https://github.com/vincento666/mini-harness.git /tmp/c06v && git -C /tmp/c06v checkout bc98637
git -C /tmp/c06v worktree add /tmp/c06base cc33c62
cd /tmp/c06v && uv sync --frozen && uv run --frozen ruff format --diff src tests \
  && uv run --frozen ruff check src tests && uv run --frozen mypy --strict src \
  && uv run --frozen coverage erase && uv run --frozen coverage run -m pytest -q \
  && uv run --frozen coverage combine && uv run --frozen coverage report --fail-under=94.2 --show-missing
npx -y @fission-ai/openspec@2.4.1 validate team-member-surface --strict
```

本次自建的三个探针（不落仓库，源码在 `/tmp/probe/`，观测 JSON 同目录）：

| 探针 | 用途 | 观测文件 |
| --- | --- | --- |
| `host_probe.py status` | 黑盒：`/health`、十键、子会话状态序列、`tool/result` 形状、SSE 帧序列 | `status_head2.json` / `status_base2.json` |
| `host_probe.py cancel` | 黑盒：取消子会话的 202、ABORTED 尾、无 `running` 残留 | `cancel_head.json` / `cancel_base.json` |
| `member_probe.py` | 函数级：三态派生、`idle` 稳定性与只读性、roster 同值、`ended` 合流 | 标准输出（§1 判据 2 各项） |
| `quota_probe.py` | 函数级：8 个真实并发 + 第 9 个拒绝 | 标准输出（§1 判据 3 各项） |

**仓库状态**：`/workspace/mini-harness-ymkxu0nb` 仍为 `trae/agent-305b297f11ef53b7@dd45448`、工作树干净；本报告是该工作区内唯一新增的未跟踪文件（`reports/`），全部临时树、venv、探针都在 `/tmp`，不随仓库交付。
