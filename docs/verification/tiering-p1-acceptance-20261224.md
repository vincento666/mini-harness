# tiering v2 P1 独立验收（2026-12-24）

- **验收对象**：`change/tiering-p1@d7074052cf2ac6d0c1063361d1011eb2a910f434`
- **基线**：`exp/agent-team-0.1.5@7b6318bb35289f4d57d199b06c3839a150c92564`
- **方式**：新会话、独立上下文；`git archive` 导出到 `/tmp/p1` 后从零建 venv（`uv run --frozen`），未改任何代码、未推分支。
- **结论**：**ISSUES**（详见文末「必须修的点」）。门禁五道全绿（`openspec validate` 红但基线同红），但**新增的校验器没有接进装配路径**，导致 `[team.presets.*]` 的坏配置从「硬报错」变成「静默接受」，且新增的读表/模型/快照行为零判据覆盖。

## 1. 范围（PASS）

```text
$ git diff --name-status 7b6318bb..d7074052
M	src/mini_harness/config/assembly.py
M	src/mini_harness/tools/subagent.py
M	tests/test_team_idle_reclaim.py
A	tests/test_team_presets.py

$ git diff --stat 7b6318bb..d7074052
 4 files changed, 418 insertions(+), 54 deletions(-)
```

- 恰好 4 个文件、418/54，与开发自述逐项一致；`tests/test_team_idle_reclaim.py` 确在清单外（已声明）。
- 无第 5 个文件；范围内只有 1 个提交，`git merge-base 7b6318bb d7074052` = `7b6318bb`（干净单提交，无 merge commit）。

## 2. 门禁复跑（五绿 + 一道基线同红）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 格式 | `uv run --frozen ruff format --check src tests` | exit 0，`175 files already formatted` |
| 风格 | `uv run --frozen ruff check src tests` | exit 0，`All checks passed!` |
| 类型 | `uv run --frozen mypy --strict src` | exit 0，`Success: no issues found in 62 source files` |
| 测试 | `uv run --frozen pytest -q` | exit 0，`1718 passed, 31 skipped in 787.78s` |
| 覆盖率 | `coverage erase / run -m pytest / combine / report --fail-under=94` | exit 0，`TOTAL 9484 543 94.27%`（地板 94、precision 2） |
| 规格 | `openspec validate --all --strict` | **exit 1**，`Totals: 22 passed, 30 failed (52 items)` |

`openspec validate` 的 30 条失败在**基线 7b6318bb 上逐字复现**（同样 `22 passed, 30 failed`、exit 1），不是本段引入；但也不能算绿。

覆盖率相关的关键读数（本段新增代码里未被任何测试执行的行）：

```text
src/mini_harness/config/assembly.py   224   9  95.98%   125, 176-185, 207, 318, 383
src/mini_harness/tools/subagent.py    261  12  95.40%   113, 159, 184, 230-231, 291, 293-295, 332, 358, 445
```

对应行义：`subagent.py:230-231` 是 `endpoint = replace(parent.endpoint, model=model)`（模型替换）、`293-295` 是从 `TeamPresetTable` 读 persona/model/skill_dirs、`332` 是子清单写 `snapshot_info`、`159/184` 是 `snapshot_info` / `team_presets` 进 `info` 与 `config_hash`、`113` 是 `TeamPresetTable.facts()`、`291` 是新表下「未知 preset」分支；`assembly.py:176-185` 是 `[subagent.presets.*].model` 的迁移报错分支。

## 3. 「互斥判据」判断（PASS）

真实 CLI（`minihns chat --provider mock`，配置放在工作区根），两种写法各跑一遍：

```text
A [team.presets.explorer]  → returncode = 0，stderr 只有 `会话 …` / `工作区 …`
B [team.preset.explorer]   → returncode = 2，stderr: INVALID_ARGUMENT: [team] 里有未知的键：preset
```

进程内直调也一致：

```text
build_team_budget({"presets": {...}}) → TeamBudget(max_tokens=0, max_wall_seconds=0, max_steps=0)
build_team_budget({"preset": {}})      → ConfigFailure(code='CONFIG_UNKNOWN_KEY', detail='[team] 里有未知的键：preset')
```

复数键被接受、单数近形被拒且码是 `CONFIG_UNKNOWN_KEY`（CLI 上呈现为 `INVALID_ARGUMENT` + 退出码 2），这一条的判断成立。

## 4. 中间态（成立，但成因与自述不同）

用 loopback 假端点（真实 httpx 出站、回 200 非流式）抓请求体：

```text
配置：[team.presets.explorer] tools=["read"] model="child-model"
命令：minihns chat --provider openai --base-url <假端点> --model parent-model --no-stream
结果：returncode = 0，stdout `> 完成`，抓到的请求数 = 1
      request[0].model = 'parent-model'
```

即：带 `model` 的配置能通过校验，请求体仍用父模型 —— 该断言成立。但**成因不是「模型位已接线但只在后续段生效」**：

1. `build_team_presets` 在生产路径**从未被调用**（`src/` 内只有定义与形参，`session/assembly.py:452` 调 `build_subagent_policy` 时没有传 `team_presets`）。
2. 因此 `provider="mock"` 时该函数会给出的 `CONFIG_INVALID_VALUE` 在真实路径上不触发：同一份 `model` 配置以 mock 跑，**退出码 0**。
3. 也因此在这次运行里模型替换分支根本没被执行（覆盖率 `subagent.py:230-231` 未覆盖），"用父模型" 是"整张表没被读"的结果，不是"读了但选择继承"的结果。
4. 成员侧的请求体**无法构造**：写了 `[team.presets]` 后 `team_spawn(preset="explorer")` 直接返回 `TOOL_ARGS_INVALID`「未知的 preset：explorer」；若同时保留 `[subagent.presets.explorer]` + `allowed_presets`，成员仍按**旧表**派生（实测子日志 `session/start`：`preset_persona='旧表的'`、`tools=['read','write']`、`model/request.model=None`），新表被静默忽略。这与新测试文件 docstring 写的「一旦写了新表就只认它」相反，而该文件里对应的 `_lead` / `_spawn` / `_wait_start` 三个 helper **没有任何用例调用**。

## 5. 夹带（小问题 2 项）

- 新增行里没有 debug 打印、`TODO`/`FIXME`、注释掉的代码、`skip`/`xfail`、`os.environ`/临时开关（逐条 grep 均无命中）。
- 但 `tests/test_team_presets.py`（130 行）里 `_lead` / `_spawn` / `_wait_start` 各只出现 1 次（= 只有定义），连同 `asyncio`/`time`/`Path`/`dispatch_call`/`HostSession`/`create_session`/`LogReadFailure`/`read_events`/`team_tool_definitions` 等一串 import 全是为这三个死函数准备的。
- 未声明且无判据的行为变化：`[subagent.presets.*]` 的失败 `detail` 键路径措辞被改了 6 处，与 diff 里「`[subagent].presets` 维持 C-10 的措辞不变」的注释相反。

```text
基线：CONFIG_INVALID_VALUE | [subagent.presets.worker].tools 必须是字符串数组
P1  ：CONFIG_INVALID_VALUE | [subagent.presets].worker.tools 必须是字符串数组
```

无测试钉住该措辞（否则上面的全量测试会红）；规格只要求「stderr 含 INVALID_ARGUMENT 与出问题的键」，所以不算规格违背，但与注释自述不符。

## 6. 回滚面（小）

- 新符号：`TeamPresetEntry` / `TeamPresetTable` / `TeamPresetSource`（`tools/subagent.py`）、`build_team_presets`（`config/assembly.py`）、`DefaultSubagentPolicy.team_presets` / `.snapshot_info`、`_child_settings(model=...)`。
- `src/` 内**没有任何模块 import 这些新符号**；唯一引用方是新增的 `tests/test_team_presets.py`。`_child_settings` 只被同类内部调用，既有测试构造 `DefaultSubagentPolicy` 全用关键字参数。
- 单独 revert 该提交时，`tests/test_team_presets.py` 必须一起删（否则 ImportError）；`tests/test_team_idle_reclaim.py` 的改动两个方向都成立（`preset` / `presets` 都触发 `CONFIG_UNKNOWN_KEY` 之一）。
- 注意：`config/__init__.py` 没有导出 `build_team_presets`（其它 `build_team_*` 都导出了），后续段接线时要补，否则装配层要从子模块 import。

## 必须修的点（ISSUES）

1. **校验器未接线 → 坏配置静默通过**。同一份坏表：写在旧键 `[subagent.presets.*]` 退出码 2 并报出键路径；写在 `[team.presets.*]` 退出码 0。四组坏形状全部复现：

```text
[team.presets.explorer] tools = "read"        → returncode = 0
[team.presets.explorer] tools=["read"] bogus=1 → returncode = 0
[team.presets.explorer] tools = ["nope"]      → returncode = 0
[team.presets.explorer.skills] kind = "nope"  → returncode = 0
对照（同内容写旧键）→ returncode = 2，INVALID_ARGUMENT: [subagent.presets].explorer.tools 必须是字符串数组
```

规格要求这些情形在装配期以退出码 2 失败、不建日志。要么把 `build_team_presets` 接进 `session/assembly.py` 并传入父会话的 provider 事实，要么本段不合入。

2. **「一旦写了新表就只认它」在实现与判据里都不成立**（见 §4 第 4 条）：新表被静默忽略、旧表胜出；新测试的三处 helper 未调用，这条判据没有任何用例。

3. **`[subagent.presets.*].model` 的迁移报错（`CONFIG_INVALID_VALUE` + 指向 `[team.presets.x].model`）零判据**（覆盖率列表里 `assembly.py:176-185` 未执行），而它是 v2 规格的 Scenario「旧键上的模型位是迁移提示」。

4. **`[subagent.presets.*]` 的错误 detail 措辞被改 6 处且无用例钉住**，与「措辞不变」的注释自相矛盾；要么改回 `[subagent.presets.<id>].<field>` 形态，要么补一条钉措辞的判据并在注释里说明。

5. **判据可追溯性**：本段分支不带任何 OpenSpec delta 或 `tasks.md` 勾选，仓库内唯一能对上的是基线里的 `changes/team-model-tiering`（其 spec 仍要求 `[team] allowed_models`，与本实现「preset 表即白名单」相反）；真正对应的规格在 `change/team-model-tiering-v2` 上。验收判据必须以 v2 分支的 spec 为准，否则在 P1 分支内看就是规格不符。

## 附：复现脚本

`/tmp/accept/check.py`（A/B/C/D/E/F 六个场次）、`/tmp/accept/probe3.py`（新表 vs 旧表派生）、`/tmp/accept/probe4.py`（两版 detail 对照）、`/tmp/accept/probe5.py`（坏形状 CLI 复现）。均在 `/tmp/p1`（`git archive d7074052` 导出的纯树）内以 `.venv/bin/python` 运行。
