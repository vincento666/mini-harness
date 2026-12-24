# team-model-tiering（Phase 3）UAT 场次

**状态**：**已由独立会话判决（2026-12-24）：整体 ISSUES，见文末「独立判决」；同日第二轮按判决修 U3 / U5 / U6 三处判据并复跑，见「第二轮判决」**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/team-model-tiering/specs/config-layering/spec.md`（REMOVED 1 条 + ADDED 4 条）、`specs/subagent-delegation/spec.md`（ADDED 3 条）。
**前置**：C-10 已合入（有 `team_spawn`）、C-08 已合入（预算词在 `stop_reason` 词表里）、D4 已拍板（2026-12-21 三条：preset 表即白名单 / mock 下写 `model` 直接失败 / 非法模型在装配期拒绝）。
**形状**：模型位在**成员表** `[team.presets.<name>]` 上，**没有** `[team] allowed_models`；普通 `subagent` 仍用 `[subagent].presets`，那里写 `model` 是迁移提示（`CONFIG_INVALID_VALUE`）。

## 口径约定（读场次判据前先看这五条）

1. **本 change 不含线路生效**：`rebind_model` 随 P4（delta `specs/subagent-delegation/spec.md:34-35`）。本文件所有 `model/request.model` 读数都是**日志事实**，不是线上请求体事实；线路仍发父模型。MUST NOT 拿日志里的 `model` 当「已在线路生效」的证据，也 MUST NOT 拿它要求 P4 的行为。
2. **`session/start.tools` 是日志事实，不是线上工具面事实**：Lead 会话的 `session/start.tools` 当前漏 6 个 Team 工具（日志 18 项、线上 24 项，根因见 ISSUE-1）。因此判「Lead 的工具面」只能读**线上** `model/request.tools`；判「成员的工具面」读成员 `session/start.tools` 是可靠的（成员不在 ISSUE-1 的坏路径上）。
3. **证据标注三档**：`measured` = 本轮（2026-12-24 复跑）原始输出已随分支归档、可复核；`recorded` = 上一轮记录，原始日志未归档、当前不可复核；`inferred` = 由代码或输出推断；`guess` = 未验证猜测。
4. **预算按会话各算各的**：`[team.budget]` 的 `max_tokens` 是**每个会话各自**的账（`loop/turn_loop.py:1806-1811` 在步末把该步 `usage` 记进本会话 `BudgetRuntime`），token 数的口径是 `input + cache_read + cache_write + output` 四桶和（`loop/turn_loop.py:192-199`）。所以「谁熔断」取决于**哪个会话自己的累计触线**，不取决于团队总量。取消置位优先于预算判定（`loop/turn_loop.py:1813-1820`）：父先熔断时子会话以 `ABORTED` 收尾，不是 `TEAM_BUDGET_EXCEEDED`。
5. **凡要 `team_spawn` 的场次必须走 `host`**：Team 工具面只由 `host` 装配时挂上（`with_team` 的唯一调用点 `session/host.py:1311`，实现在 `components.py:541-557`）。`minihns run` 不挂 Team 工具，用它跑 U1 / U2 / U5 会得到「模型找不到 `team_spawn`」的假失败——这不是判据失败，是入口选错。

## 人专场次

预计 0 个——本 change 是配置面 + 派发面，无 tty 交互、无屏幕观感。若实测出现需要人眼的场次，先问人「继续代跑还是人来跑」。

## 跑前准备

```bash
export UV_CACHE_DIR="$PWD/.tmp/uv-cache"
rm -rf /tmp/tiering-uat && mkdir -p /tmp/tiering-uat/sessions /tmp/tiering-uat/ws
cat > /tmp/tiering-uat/mini.config.toml <<'TOML'
[team]
enabled = true

[team.presets.explorer]
tools = ["read", "glob", "grep"]
model = "deepseek-chat"

[team.presets.implementer]
tools = ["read", "write", "edit", "bash"]
model = "deepseek-reasoner"

[team.presets.reviewer]
tools = ["read"]
TOML
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(16))')"
uv run --frozen minihns host --http --host 127.0.0.1 --port 7831 \
  --config /tmp/tiering-uat/mini.config.toml \
  --provider deepseek --model deepseek-reasoner --proxy "$HTTPS_PROXY" \
  --session-dir /tmp/tiering-uat/sessions --workspace /tmp/tiering-uat/ws \
  --allow-auto-approval
```

所有请求带 `Authorization: Bearer $MINIHNS_HOST_TOKEN`。

> 第二轮复跑用的是另一套目录（`/tmp/tiering-r2/`，每个场次一个 `--session-dir`），产物已归档；上面的 `/tmp/tiering-uat/` 是第一轮的路径，保留作复现口径。

## 场次

### U1 · 绑定生效

父会话用 `deepseek-reasoner` 起跑，让它用 `team_spawn(name="scout", preset="explorer", task="读 AGENTS.md 首段并复述")` 建一个成员。

看：成员日志每条 `model/request.model` 都是 `deepseek-chat`；父会话是 `deepseek-reasoner`；两边 `provider` / `base_url` / `api_key_env` 逐字相同。

### U2 · 未绑定即继承

用配置里的 `reviewer`（不写 `model`）建一个成员：`team_spawn(name="scout", preset="reviewer", task="读 AGENTS.md 首段并复述")`。

看：该成员每条 `model/request.model` 等于父会话的模型。

### U3 · 旧键上的模型位是硬失败

把配置改成只写 `[subagent.presets.explorer] model = "deepseek-chat"`（`[team.presets.explorer]` 去掉 `model`）。**该表必须同时写 `tools`**：`_preset_entries` 先校 `tools`（`config/assembly.py:140-142`）后校 `model`（`:179-190`），缺 `tools` 时撞到的是 `tools 必须是字符串数组`，根本走不到迁移提示——那样本场次测的就不是它要测的东西。

```toml
[team]
enabled = true

[team.presets.explorer]
tools = ["read", "glob", "grep"]          # 不加 model

[subagent.presets.explorer]
tools = ["read", "glob", "grep"]
model = "deepseek-chat"                   # 旧键上的模型位 = 迁移提示
```

看（三条，全部按规格口径写）：

1. **退出码 2**，`sessions/` 下没有新日志（`CONFIG_INVALID_VALUE` 这一类失败一律在会话开始之前结束）。
2. **内部码是 `CONFIG_INVALID_VALUE`、CLI 面上印 `INVALID_ARGUMENT`**：`_invalid()` 的缺省码是 `CONFIG_INVALID_VALUE`（`config/assembly.py:66`），CLI 把配置失败统一印成 `INVALID_ARGUMENT`（主规格 `openspec/specs/config-layering/spec.md:36`、`:104`）。所以**判据钉内部码与退出码，不钉 stderr 里的字面**——stderr 里不会出现 `CONFIG_INVALID_VALUE` 这七个字。
3. **`detail` 指向新键**：须同时出现 `[team.presets.explorer].model`（或 `[team.presets.explorer]` + `model`）与「不接受」的意思；MUST NOT 被静默接受、也 MUST NOT 被静默丢弃。

附加观察（不是判据）：`minihns host` 的启动期**不校验**这个键，错误暴露在 `POST /sessions`（HTTP 400、同样零日志）。这是规格如此——host 没有进程级装配点，校验落在建会话的装配里（`session/host.py:1357`）。

### U4 · 工具面没有模型

`GET /sessions` / 会话日志里看 `session/start.tools`，并读工具定义。

看：`subagent` / `team_spawn` 的入参里没有 `model` / `tier` / `auto`；成员的工具表与其 preset 声明一致，与模型无关。

### U5 · 熔断不换模型（两条独立路径，各判各的）

旧版把两件事混成一场：额度小的时候**先熔断的其实是父**，成员是被取消传播带走的 `ABORTED`，却按「成员要 `TEAM_BUDGET_EXCEEDED`」去判，必然判不出是哪条在起作用。现在拆成两场，**控制变量只有额度**，判据各钉各的 `stop_reason`。

#### U5a · 成员自熔断（父不触线）

`[team.budget] max_tokens` 取一个**高于父的累计、低于成员的累计**的值（本轮 60000）。成员 preset 绑 `model = "deepseek-chat"`，任务让它在**同一步里并行读 6 个大文件**（每个显式 `limit=200`），把单步用量顶上去；父只做「派发 → `wait_agent` → 总结」。

看：

- **成员** `turn/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`，且成员**自己的**累计用量 > 上限（本轮 84172 > 60000）。
- **父**的两轮 `turn/end.stop_reason` 都是 `MODEL_COMPLETED`（父未触线）；父 `tool/result` 是创建回执 `outcome=OK` / `成员已创建：…`，不是完成。
- 成员 `model/request.model` 只有一个取值（= 绑定值），没有换模型的第二次调用。
- 成员不是被取消的：它的 `tool/result` 里没有 `ABORTED_BEFORE_DISPATCH`。

#### U5b · 父先熔断（取消传播到成员）

`[team.budget] max_tokens` 取一个**父的第一步就会触线**的值（本轮 50）。父第一步就调 `team_spawn`。

看：

- **父** `turn/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`，`steps=1`（步末记账在工具已执行之后，所以成员确实建出来了）。
- **成员** `turn/end.stop_reason == "ABORTED"`（不是 `TEAM_BUDGET_EXCEEDED`），它最后一条 `tool/result.outcome == "ABORTED_BEFORE_DISPATCH"`（取消置位先于预算判定，`loop/turn_loop.py:1813-1820`）。
- 父 `tool/result` 仍是 `outcome=OK` / `成员已创建：…`——**这是创建回执，不是「委派完成」**，本场次 MUST NOT 把它读成父的成功委派。
- 成员 `model/request.model` 只有一个取值，没有换模型重试。

### U6 · 零回归

**基线是本 change 的父提交 `d8cbbade`，不是 `main@dd45448`**：`main..aea1260` 相隔 361 个提交，拿 `main` 比会把 exp 侧一年的改动算到这个 change 头上。三态同题跑一遍：① 基线 `d8cbbade`；② 本分支、不写 `[team]` 段（team 关）；③ 本分支、只开 Team（`[team] enabled = true`，不写任何成员 `model`）。三态都用普通 `subagent` 派同一个任务。

看（**钉事件与字段，不钉文案**——文案会随文案改动漂移，模型自然语言更不可能逐字复现）：

1. **`/health` 三项逐字同**：`protocol == 1`、`features == ["delta","chunks"]`、`capabilities` 键集恰好 5 个 `{allow_danger_full_access, allow_auto_approval, max_sessions, queue_depth, approval_timeout_seconds}`（键集与取值都同）。
2. **事件词表不变**：`git grep "model/selected" -- src tests` 无命中；三态会话日志的 `type` 集合逐项相同。
3. **普通 `subagent` 的结构化回执不变**：父 `tool/result.outcome == "OK"`，`payload.subagent.receipt == 1`、键集恰好 8 个 `{receipt, child_session_id, status, stop_reason, turns, steps, duration_ms, failure_code}`、`status=ok`、`stop_reason=MODEL_COMPLETED`、`turns=1`、`steps=2`、`failure_code=null`。
4. **子会话工具表**：基线 16 项 = 本分支 team 关 16 项（逐字同）；本分支 team 开为 22 项（= 16 + 6 个 Team 工具，属预期：Team 通道开着时子会话继承 Team 能力）。子会话 `turn/end.stop_reason == "MODEL_COMPLETED"`。
5. **MUST NOT 拿文案当判据**：三态 `tool/result` 的正文按 `子会话 <child_session_id> 结束（MODEL_COMPLETED）` + `子会话最后的文本：` + 模型正文拼装，只有 child id 必然不同、模型正文天然不可复现。判「措辞没变」只看**模板段落数与固定前缀**，不看逐字。

## 观察表

> 本表只填「观察值」。**「判决」列留空**，由独立会话判决。
> 执行事实：分支 `uat/team-model-tiering`，第一轮基线 `aea1260`、2026-12-24T01:06Z–01:22Z；第二轮（修判据后复跑 U3 / U5 / U6）2026-12-24T02:10Z–02:30Z，同样走真实端点
> `api.deepseek.com` + 真实 `DEEPSEEK_API_KEY`；宿主命令按上文「跑前准备」，模型名用
> `deepseek-chat` / `deepseek-reasoner`（端点 `/models` 只列 `deepseek-flash` / `deepseek-v4-pro`，
> 这两个名字是别名，端点实测接受，响应 `model` 一律回 `deepseek-flash`）。
> 证据标注见「口径约定」第 3 条：`measured` = 本轮原始输出已归档可复核；`recorded` = 上一轮记录、原始日志未归档。
> **第 1 / 2 / 4 行（U1 / U2 / U4）本轮未复跑**，其原始日志随上一轮沙箱回收丢失，标注按 `recorded` 读，见 ISSUE-3 残留。
> 第二轮 U3 / U5 / U6 的原始输出归档在 `docs/verification/team-model-tiering-uat-evidence/`（含 `SHA256SUMS`）。

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | **measured**：父会话 `0ae063669bd841d1923edc583bfe7dc7`（`--model deepseek-reasoner` 起跑）`session/start.model=deepseek-reasoner`，四条 `model/request.model`（U1 轮 2 条 + U2 轮 2 条）全为 `deepseek-reasoner`；成员 `b72518c4b2ab4033ac356e384895c12e`（`team_spawn preset=explorer`）`session/start.model=deepseek-chat`、`parent_session_id=0ae06366…`，2 条 `model/request.model` 全为 `deepseek-chat`；两边的 `provider=deepseek` / `base_url=https://api.deepseek.com` / `api_key_env=DEEPSEEK_API_KEY` 逐字相同；成员 `session/start.tools=["read","glob","grep"]`。<br>**measured（附加观测）**：同一场景把 `base_url` 指向本地记录反代再转真实 `api.deepseek.com`（凭据仍是真实 `DEEPSEEK_API_KEY`）时，成员那 2 次**线上请求体** `model=deepseek-reasoner`（即父模型），日志里记的 `deepseek-chat` 没有出现在任何线上请求体里。<br>原始输出见 §证据 U1 | **符合（非缺陷，P4 欠账）**。四项判据 measured 全中，且与代码逐点一致：有绑定时只替换子 `endpoint.model`、provider 沿用父实例（`src/mini_harness/tools/subagent.py:228-231`、`:362`）。附加观测「线上请求体发父模型」= **规格如此**：delta `specs/subagent-delegation/spec.md:34-35`、`:45` 明写 `rebind_model` 随 P4、线路仍发父模型、MUST NOT 读成请求体已生效；`tasks.md` 2.5 亦标未实现。代价是「日志说 chat、线路发 reasoner」双真相，与 design §2.2「两处必须同源」方向相反 → 归档门禁不通过，见文末整体结论。 |
| 2 | U2 | **measured**：同一父会话下成员 `ca7d2164f043461da2ec81758ed1e08e`（`team_spawn preset=reviewer`，配置里该 preset 未写 `model`）`session/start.model=deepseek-reasoner`（= 父模型），2 条 `model/request.model` 均为 `deepseek-reasoner`；`provider` / `base_url` / `api_key_env` 与父逐字相同；`session/start.tools=["read"]`。<br>原始输出见 §证据 U2 | **符合**。成员 `session/start.model` 与 2 条 `model/request.model` 都等于父的 `deepseek-reasoner`，三事实逐字同，`session/start.tools=["read"]` 与 `reviewer` 声明一致；与代码一致（`model is None` 时 `endpoint` 原样取父，`src/mini_harness/tools/subagent.py:228-231`）。 |
| 3 | U3 | **measured**（本轮复跑 `u3/u3a`：带 `tools` 的旧键上写 `model`）：退出码 **2**、stdout 空、`sessions/` 零日志；stderr 原文 `INVALID_ARGUMENT: [subagent.presets.explorer] 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent`。<br>**measured**（`u3/u3b`：`[team.presets.explorer] model = ""`）：退出码 2、`INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串`、零日志；**measured**（`u3/u3c`：`tier = "fast"`）：退出码 2、`…里有未知的键：tier`、零日志。<br>**measured**：内部码是 `CONFIG_INVALID_VALUE`（`config/assembly.py:66` 的缺省码；`tests/test_team_presets.py::test_a_model_on_the_legacy_table_is_a_migration_hint` 1 passed），而 CLI 面印 `INVALID_ARGUMENT`——两者同时成立，不是矛盾。<br>**measured**（host 路径）：启动成功（`host 监听 http://127.0.0.1:7841`），`POST /sessions` → HTTP **400**、同一条 detail、`sessions/` 零日志。<br>原始输出见 §证据 U3 | **符合（判据已修，实现未改）**。三条判据 measured 全中：exit 2、零日志、`detail` 指向 `[team.presets.explorer].model`。旧版两处缺陷（「stderr 含 `CONFIG_INVALID_VALUE`」的错口径、场次配置缺 `tools`）已在本文件修掉。残留 **ISSUE-4**：delta 同名场景的 WHEN 仍缺 `tools`，属规格面，不在本轮白名单。 |
| 4 | U4 | **measured**：`SubagentArgs.model_json_schema()` 的 `properties=[task,max_steps,sandbox]`、`TeamSpawnArgs` 的 `properties=[name,task,preset]`；两者 `additionalProperties=false` 且 `model_config.extra=forbid`；对两份 schema 递归扫键名 `model` / `tier` / `auto`，命中 **0** 条。<br>**measured**：`agent_preset` 只在部署配了 `[subagent].allowed_presets` 时由 `_args_model` 动态加入（`src/mini_harness/tools/subagent.py:497-511`）；本场次配置未配，故 schema 里没有该字段。<br>**measured**：成员 `session/start.tools` 与 preset 声明逐字一致（explorer `["read","glob","grep"]`、reviewer `["read"]`）；线上实际工具数（记录反代 `tools_count`）：父 24、explorer 成员 3。<br>**measured（口径差异）**：父 `session/start.tools` 只有 18 项、**不含** team 工具，而同一会话 `model/request.tools` 有 24 项、含 `send_message` / `team_spawn` 等 6 个 team 工具。<br>原始输出见 §证据 U4 | **符合（附 1 条既有缺陷，不属本 change）**。判决方独立复扫：`subagent` 属性 `{task,max_steps,sandbox}`、`team_spawn` 属性 `{name,task,preset}`，两者 `additionalProperties=false`、`extra=forbid`，递归命中 `model` / `tier` / `auto` = 0；`agent_preset` 只在部署配了白名单时动态加入（`src/mini_harness/tools/subagent.py:497-511`）；成员工具表与 preset 声明逐字一致（explorer 3 项、reviewer 1 项）。口径差异（父 `session/start.tools` 18 项 vs 线上 24 项）判 **既有缺陷、不属本 change 白名单**：`start_session` 在挂 Team 工具之前就用未接线的 env 写日志（`src/mini_harness/session/host.py:1368` 早于 `:1305-1312` 的 `with_team`，实现见 `src/mini_harness/components.py:541-557`），由 C-07/C-10 引入，见文末 ISSUE-1。 |
| 5 | U5a | **measured**（成员自熔断，`max_tokens=60000`）：父 `0cf078ca50744671834e0d4274788e16`（deepseek-reasoner）5 条 `model/request`、四桶累计 **48282** < 60000，两轮 `turn/end` 均 `MODEL_COMPLETED`；父 `tool/result` = `OK / 成员已创建：bf07a2f68c0c4c9d96cc475f567c165d`（创建回执，不是完成）。成员 `bf07a2f68c0c4c9d96cc475f567c165d`（deepseek-chat，preset=explorer）2 条 `model/request`、四桶累计 **84172**（4558 + 79614）> 60000，`turn/end.stop_reason=TEAM_BUDGET_EXCEEDED`、`steps=2`；成员 6 条 `read` 结果全 `OK`，无 `ABORTED_BEFORE_DISPATCH`（不是被取消的）。<br>**measured**：成员 `model/request.model` 只有 `deepseek-chat` 一个取值，无第二次换模型调用。<br>原始输出见 §证据 U5a | **符合**。成员自己烧穿 → 成员按 `TEAM_BUDGET_EXCEEDED` 收尾；父在同一额度下两轮都 `MODEL_COMPLETED`，两者是**各算各的账**（`loop/turn_loop.py:1806-1811`）。 |
| 6 | U5b | **measured**（父先熔断，`max_tokens=50`）：父 `23398c48b4754182aa04fca764ccf529` 1 条 `model/request`、累计 8870 > 50，`turn/end.stop_reason=TEAM_BUDGET_EXCEEDED`、`steps=1`；父 `tool/result` 仍是 `OK / 成员已创建：231b4404d840417fae2914bf064d7300`（创建回执，**不是**「委派完成」）。成员 `231b4404d840417fae2914bf064d7300` 1 条 `model/request`、累计 4213，`turn/end.stop_reason=ABORTED`、`steps=1`，最后一条 `tool/result.outcome=ABORTED_BEFORE_DISPATCH`（正文 `取消在派发之前置位，这个调用没有开始：read`）。<br>**measured**：成员 `model/request.model` 只有 `deepseek-chat` 一个取值，无换模型重试。<br>原始输出见 §证据 U5b | **符合**。父先触线 → 取消置位 → 取消判定先于预算判定（`loop/turn_loop.py:1813-1820`），所以成员是 `ABORTED` 而不是 `TEAM_BUDGET_EXCEEDED`；这正是主规格「取消传播到子会话…按 ABORTED 收尾」的既定语义（`openspec/specs/subagent-delegation/spec.md:101-108`、`:343-346`）。旧版把两条路径混成一场、拿成员 `TEAM_BUDGET_EXCEEDED` 去判父先熔断的场景，是文档缺陷，已拆开。 |
| 7 | U6 | **measured**（基线 `d8cbbade` / 本分支 team 关 / team 开，三态同题）：`/health` 逐字同 —— `protocol=1`、`features=["delta","chunks"]`、`capabilities` 五键同值。<br>**measured**：`git grep "model/selected" -- src tests` 无命中；三态会话日志的 `type` 集合逐项相同。<br>**measured**：普通 `subagent` 回执三态逐字段同 —— `outcome=OK`、`payload.subagent.receipt=1`、键集 8 个、`status=ok`、`stop_reason=MODEL_COMPLETED`、`turns=1`、`steps=2`、`failure_code=null`。<br>**measured**：子会话 `session/start.tools` —— 基线 **16** 项、team 关 **16** 项（逐字同）、team 开 **22** 项（= 16 + 6 个 Team 工具，属预期）；子会话 `turn/end=MODEL_COMPLETED` 三态同。<br>**measured**：`tool/result` 正文模板三态同为 `子会话 <child_id> 结束（MODEL_COMPLETED）` + `子会话最后的文本：`，只有 child id 与模型正文不同（模型自然语言不可复现）。<br>**measured**：Lead 的 `session/start.tools` 三态都是 18 项（team 开也不含 Team 工具）= ISSUE-1 现象复现。<br>原始输出见 §证据 U6 | **符合（形状面与字段面全同；文本面已不作判据）**。基线改成 `d8cbbade` 后，旧版「与 `main` 措辞不同」的差异消失：那段措辞差异来自 exp 侧 `59ee287` / `828cdaf`，与本 change 无关。旧判据「文本逐字不变」不可执行，已换成上列五项。 |

## 独立判决

> 判决者：独立会话（未参与执行）。依据：本文件记录的观察值与证据 + 只读复核（读规格 / 读码 / 本地无端点复现）。
> 执行方的措辞未被当作结论；可本地复现的项（U3 退出码与措辞、U4 schema 扫描、U6 事件词表）已自行复现。

### 整体结论：**ISSUES**（第一轮，2026-12-24T01:22Z）

不判 PASS：判据本身有三处文档缺陷（U3 / U5 / U6 的场次设计与预期口径），修完必须复跑受影响场次；且原始证据未随分支保留、`measured` 标注不可复核。
不判 BLOCKED：三条已知不一致全部定性完毕（都不是本 change 的实现缺陷），U1 / U2 / U4 与 U5 的模型轴已可判。

> 第一轮的结论与证据保持原样存档，不做改写；修完判据后的复跑结论见下文「第二轮判决」。**整体结论在两轮之后仍是 ISSUES**，理由不是判据（判据已修完），而是 `tasks.md` 的 P4 欠账与 ISSUE-1 / ISSUE-4。

| 场次 | 判决 | 一句话 |
| --- | --- | --- |
| U1 | 符合（P4 欠账） | 日志面四项全中；线路发父模型是 delta 明文随 P4，不是缺陷 |
| U2 | 符合 | 未绑定即继承父端点模型，逐点同 |
| U3 | 部分符合 | 实现合规格（exit 2 / 零日志 / detail 指向新键）；文档预期（`CONFIG_INVALID_VALUE` 字面）过时，场次配置本身非法 |
| U4 | 符合（附既有缺陷） | schema 零模型字段、成员工具面 = preset；Lead 的 `session/start.tools` 漏 team 工具另计 ISSUE-1 |
| U5 | 部分符合 | 熔断不换模型三档全中；低额度 `ABORTED` 是取消传播的既定语义，场次缺控制变量 |
| U6 | 部分符合 | 形状面全中；「文本逐字不变」基线选错且判据不可执行 |

### 三条已知不一致的定性

| 不一致 | 定性 | 依据 |
| --- | --- | --- |
| U1 成员线上请求体发父模型 | **规格如此**（`rebind_model` 随 P4） | delta `specs/subagent-delegation/spec.md:34-35`、`:45`；`tasks.md` 2.5 未实现；代码 `tools/subagent.py:228-231`、`:362` |
| U3 host 启动期不校验、CLI 印 `INVALID_ARGUMENT` | **文档预期过时**（另加 **文档缺陷**：场次配置缺 `tools`） | 主规格 `openspec/specs/config-layering/spec.md:36`、`:104`；design §4.3；`config/assembly.py:140-142`、`:179-190`；`session/assembly.py:332`；`session/host.py:1357` |
| U5 低额度下成员收尾成 `ABORTED` | **规格如此**（父先熔断 → 取消传播） | 主规格 `openspec/specs/subagent-delegation/spec.md:101-108`、`:343-346`；delta 只钉「不换模型」 |

### 需修（文档面，不动产品与测试代码）

1. **U3 场次**：`[subagent.presets.explorer]` 必须带 `tools`；「stderr 含 `CONFIG_INVALID_VALUE`」改成「内部码 `CONFIG_INVALID_VALUE`、CLI 面印 `INVALID_ARGUMENT`」；delta 的同名场景 WHEN 也缺 `tools`，一并补。（前半已做：见「场次 U3」；delta 那一半不在本轮白名单，转 ISSUE-4。）
2. **U5 场次**：拆成「成员自熔断」与「父先熔断」两条，各自写预期 `stop_reason`（前者 `TEAM_BUDGET_EXCEEDED`，后者取消传播 `ABORTED`）。（已做：见「U5a / U5b」。）
3. **U6 场次**：基线改为本 change 的父提交（`d8cbbade`）而不是 `main@dd45448`（相隔 361 个提交）；「文本逐字不变」改为钉事件类型与结果字段。（已做：见「场次 U6」。）
4. **证据归档**：原始会话日志与 `wire.jsonl` 只在 `/tmp`，未随分支保留，`measured` 不可复核。复跑时把关键 `jq` 输出与 `wire.jsonl` 落到 `docs/verification/team-model-tiering-uat-evidence/` 并附 `SHA256SUMS`。（U3 / U5 / U6 已做：见「证据归档」；U1 / U2 / U4 的原始日志已随沙箱回收，无法补。）

### 问题单

- **ISSUE-1（中，另开 change，不属本 change 白名单）**：Lead 会话 `session/start.tools` 漏掉 6 个 Team 工具（日志 18 项，线上请求 24 项），日志不再是工具面的唯一真源（不变量 A / F）。根因：`session/host.py:1368` 先用未接线的 env 写 `session/start`，`:1305-1312` 之后才 `with_team`。证据：本文件 U4「口径差异」、U6「team 开 22 项 vs Lead 18 项」。由 C-07/C-10 引入，非本 change 回归。**状态：未决（第二轮复现了同一现象）。**
- **ISSUE-2（低，文档面）**：本文件 4 处需修（见上「需修」）。**状态：已关闭** —— 4 处全部落到本文档，U3 / U5 / U6 已复跑出新观察值（见「第二轮判决」）。
- **ISSUE-3（低，证据面）**：第一轮 `measured` 标注缺少可复核的原始日志归档（`/tmp` 已随沙箱丢失）。**状态：部分关闭** —— U3 / U5 / U6 的原始输出已归档并附 `SHA256SUMS`，可复核；**U1 / U2 / U4 的原始日志不可恢复**（上一轮沙箱已回收，`/tmp` 与共享盘均无副本），这三行的 `measured` 只能按 `recorded` 读，本轮按要求未重跑。若要恢复可复核性，需重跑 U1 / U2 / U4（另开委派）。
- **ISSUE-4（低，规格面，本 change 白名单外）**：delta `specs/config-layering/spec.md` 的「旧键上的模型位是迁移提示」场景 WHEN 只写 `[subagent.presets.explorer] model = "deepseek-chat"`、没写 `tools`，按字面执行撞到的是 `tools 必须是字符串数组`（`config/assembly.py:140-142` 先于 `:179-190`），场景测不到它声称的迁移提示。修法同本文件 U3（补 `tools`），需 change 所有者改 delta 并重跑 `openspec validate`。

### 归档门禁现状（供人裁）

`tasks.md` 的 2.1 / 2.2 / 2.5 / 3.1 / 3.2 / 3.3 未勾（判据随 P4），4.1–4.5 未做；U1 的「日志 / 线路双真相」未消。**本 change 不得归档，不得合入 `exp` / `main`，不得 promote。** 本判决只动本文档，未改产品代码、未勾 `tasks.md`、未合并任何分支。

（第二轮之后不变：门禁的拦点从「判据有缺陷」换成了「P4 欠账 + ISSUE-1 / ISSUE-4」，见下。）

## 第二轮判决（修判据后复跑 U3 / U5 / U6）

> 判决者：同上独立会话。本轮只改 `docs/verification/` 下的判据与证据，未改 `src/`、`tests/`、`openspec/specs/`。
> 复跑时间 2026-12-24T02:10Z–02:30Z，真实端点 `api.deepseek.com` + 真实 `DEEPSEEK_API_KEY`；
> 产物归档在 `docs/verification/team-model-tiering-uat-evidence/`（44 个文件，243609 B；`SHA256SUMS` 覆盖 43 个，`sha256sum -c` 43/43 OK）。

### 结论：三场判据缺陷已消，整体仍是 **ISSUES**

| 场次 | 第一轮 | 第二轮 | 变化的原因 |
| --- | --- | --- | --- |
| U3 | 部分符合 | **符合** | 场次配置补上 `tools`、预期口径改成「内部码 `CONFIG_INVALID_VALUE` / CLI 印 `INVALID_ARGUMENT`」后，三条判据一次全中（exit 2、零日志、detail 指向新键） |
| U5a | 部分符合 | **符合** | 拆出「成员自熔断」后，额度取 60000：成员 84172 触线、父 48282 不触线，判据变得可区分 |
| U5b | 部分符合 | **符合** | 拆出「父先熔断」后，额度取 50：判成员 `ABORTED` + `ABORTED_BEFORE_DISPATCH`，不再错误地要求它 `TEAM_BUDGET_EXCEEDED` |
| U6 | 部分符合 | **符合** | 基线换成 `d8cbbade`、「文本逐字」换成五项事件/字段判据后，三态逐字段全同 |
| U1 / U2 / U4 | 符合 / 符合 / 符合（附既有缺陷） | **未复跑** | 按要求只复跑受影响场次；其原始日志不可恢复，见 ISSUE-3 残留 |

不判 PASS 的四条理由（都与本轮判据无关）：

1. `tasks.md` 2.1 / 2.2 / 2.5 / 3.1 / 3.2 / 3.3 仍未勾、4.1–4.5 未做——判据随 P4（线路生效 `rebind_model`）。
2. U1 的「日志说 `deepseek-chat`、线路发 `deepseek-reasoner`」双真相未消，与 design §2.2「两处必须同源」方向相反。
3. ISSUE-1 未决（Lead 日志工具面漏 6 个 Team 工具），本轮复现。
4. ISSUE-4 新增（delta 同名场景缺 `tools`，规格面待修）。

### 本轮改动的落点（文件:行，行号对应本次提交后）

| 改动 | 落点 |
| --- | --- |
| 新增「口径约定」五条（日志事实 vs 线上事实、`session/start.tools` 口径、证据标注三档、预算按会话记账、Team 工具只在 host 挂） | 本文件 `:8-14` |
| U3 场次：补 `tools`、预期改成「内部码 `CONFIG_INVALID_VALUE` / CLI 印 `INVALID_ARGUMENT`」、写清 host 启动期不校验 | 本文件 `:66-89` |
| U5 拆场：U5a 成员自熔断 / U5b 父先熔断，各钉自己的 `stop_reason` | 本文件 `:96-120` |
| U6 场次：基线改 `d8cbbade`、五项事件/字段判据取代「文本逐字不变」 | 本文件 `:122-132` |
| 观察表换成本轮 `measured`（U3 / U5a / U5b / U6 四行） | 本文件 `:149`、`:151`、`:152`、`:153` |
| 证据：U3 / U5a+U5b / U6 改为指向归档文件 | 本文件 `:306-338`、`:369-402`、`:403-450` |
| 证据归档目录与复核方式 | 本文件 `:451`；`team-model-tiering-uat-evidence/SHA256SUMS` |

### 证据标注的残余风险（写清，不掩饰）

- U1 / U2 / U4 仍是 `recorded`：上一轮沙箱已回收，`/tmp/tiering-uat/` 与共享盘都没有副本。这三场的结论本身没有被动摇（都判「符合」），但**当前无法用原始日志复核**。
- `wire.jsonl`（U1 的线路侧记录）同样不可恢复；U1 的「线上请求体发父模型」这一附加观测只剩第一轮转录。
- 会话日志以 `.jsonl.gz` 归档（无损压缩）：`zcat <file> | sha256sum` 应等于 `MANIFEST.md` 里登记的「解压后 sha256」。

## 证据

> 下列命令在本分支工作区（第一轮 HEAD `aea1260`；U3 / U5 / U6 的第二轮产物已归档，见「证据归档」）。
> `jq` 过滤会话日志的通用写法：
> `jq -c 'select(.type=="model/request") | {model:.payload.model, provider:.payload.provider, base_url:.payload.base_url, api_key_env:.payload.api_key_env}' <log>`

### 证据 U1

> **原始日志不可复核**：下列输出是第一轮的转录（`/tmp/tiering-uat/sessions*/` 随上一轮沙箱回收丢失，`wire.jsonl` 同），本轮按要求未重跑。以下是 `recorded`，不是本轮 `measured`。

```bash
# 父会话与成员会话的模型位（两文件同一命令各跑一次）
jq -c 'select(.type=="session/start") | {model:.payload.model, parent:.payload.parent_session_id, tools:.payload.tools}' \
  /tmp/tiering-uat/sessions/0ae063669bd841d1923edc583bfe7dc7.jsonl \
  /tmp/tiering-uat/sessions/b72518c4b2ab4033ac356e384895c12e.jsonl
```
```text
{"model":"deepseek-reasoner","parent":null,"tools":["read","write","edit","glob","grep","bash","subagent","skill","exit_plan_mode","present","ask_user","todo","get_todos","get_goal","create_goal","update_goal","memory","memory_write_topic"]}
{"model":"deepseek-chat","parent":"0ae063669bd841d1923edc583bfe7dc7","tools":["read","glob","grep"]}
```
```text
# model/request（父 4 条＝U1 轮 2 + U2 轮 2 / 成员 2 条）
父：deepseek-reasoner ×4，provider=deepseek，base_url=https://api.deepseek.com，api_key_env=DEEPSEEK_API_KEY
成员：deepseek-chat ×2，provider=deepseek，base_url=https://api.deepseek.com，api_key_env=DEEPSEEK_API_KEY
# 派生工具调用
{"name":"team_spawn","arguments":{"name":"scout","preset":"explorer","task":"读 AGENTS.md 首段并复述"}}
{"outcome":"OK","content":"成员已创建：b72518c4b2ab4033ac356e384895c12e"}
```

附加观测用的记录型反代（只在 `/tmp`，不入仓库；不替换模型，凭据与端点都是真的）：

```bash
# 反代把 /chat/completions 原样转发 api.deepseek.com，并记录请求体里的 model
uv run --frozen python /tmp/tiering-uat/rec-proxy.py 7900 /tmp/tiering-uat/wire.jsonl &
uv run --frozen minihns host --http --port 7893 --config /tmp/tiering-uat/mini.config.toml \
  --provider deepseek --model deepseek-reasoner --base-url http://127.0.0.1:7900 \
  --session-dir /tmp/tiering-uat/sessions-wire --workspace /tmp/tiering-uat/ws --allow-auto-approval
# 同一句 team_spawn(name="scout", preset="explorer", task="读 AGENTS.md 首段并复述")
```
```text
# wire.jsonl（顺序即到达顺序；tools_count=24 是父、3 是成员）
{"model":"deepseek-reasoner","tools_count":24,"has_team_spawn":true,"stream":true}
{"model":"deepseek-reasoner","tools_count":3,"has_team_spawn":false,"stream":null}
{"model":"deepseek-reasoner","tools_count":24,"has_team_spawn":true,"stream":true}
{"model":"deepseek-reasoner","tools_count":3,"has_team_spawn":false,"stream":null}
# 同一次运行的成员日志（sessions-wire/a8cafc90fec746b09ec324b0c00933d9.jsonl）
{"model":"deepseek-chat","parent":"4e229982994a441ab07a4018c1b87bb3","tools":["read","glob","grep"]}
model/request.model = deepseek-chat ×2
```

### 证据 U2

> **原始日志不可复核**（同 U1）：下面是第一轮的转录，本轮未重跑；按 `recorded` 读。

```text
session/start（成员 ca7d2164f043461da2ec81758ed1e08e）
{"model":"deepseek-reasoner","parent":"0ae063669bd841d1923edc583bfe7dc7","tools":["read"]}
model/request.model = deepseek-reasoner ×2；provider=deepseek；base_url=https://api.deepseek.com；api_key_env=DEEPSEEK_API_KEY
turn/end.stop_reason = MODEL_COMPLETED
```

### 证据 U3

> 本轮复跑（2026-12-24T02:2xZ）。产物：`docs/verification/team-model-tiering-uat-evidence/u3/`。三例都只做配置期失败，不发任何模型请求（`sessions/` 零日志）。

```bash
# (a) 旧键上写 model（该表带 tools，才走得到迁移提示）
uv run --frozen minihns run --config docs/verification/team-model-tiering-uat-evidence/u3/u3a.config.toml \
  --provider deepseek --model deepseek-reasoner --proxy "$HTTPS_PROXY" \
  --session-dir /tmp/e-u3a --workspace /tmp/tiering-r2/ws -p "说 hi"
# (b) 新键上写空模型名 / (c) 新键上写 tier
#   配置见 u3/u3b.config.toml、u3/u3c.config.toml，命令同上
```
```text
u3a: exit=2  stdout 空  sessions/ 零日志
     stderr: INVALID_ARGUMENT: [subagent.presets.explorer] 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent
u3b: exit=2  stderr: INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串
u3c: exit=2  stderr: INVALID_ARGUMENT: [team.presets].explorer 里有未知的键：tier
```
```bash
# 内部码是不是 CONFIG_INVALID_VALUE：由判据测试钉住（缺省码见 config/assembly.py:66）
uv run --frozen pytest -q tests/test_team_presets.py::test_a_model_on_the_legacy_table_is_a_migration_hint
```
```text
1 passed in 0.20s      # 断言的是 ConfigFailure.code == "CONFIG_INVALID_VALUE"，与 CLI 印 INVALID_ARGUMENT 不矛盾
```
```text
# host 路径（u3/u3host.*）：启动期不校验，POST /sessions 才失败
stderr: host 监听 http://127.0.0.1:7841
GET /health → 200（protocol=1 / features 两项 / capabilities 五键）
POST /sessions → HTTP 400  {"error": {"code": "INVALID_ARGUMENT", "detail": "[subagent.presets.explorer] 不接受 model：…"}}
sessions/ 零日志
```

### 证据 U4

> **原始日志与 `wire.jsonl` 不可复核**（同 U1）：下面是第一轮的转录，本轮未重跑；按 `recorded` 读。
> 其中「父 `session/start.tools` 18 项 vs 线上 24 项」这一现象本轮在 U6 三态里复现（Lead 恒为 18 项）。

```bash
uv run --frozen python - <<'PY'
from mini_harness.tools.subagent import SubagentArgs
from mini_harness.tools.team_messaging import TeamSpawnArgs
for name, model in (("subagent", SubagentArgs), ("team_spawn", TeamSpawnArgs)):
    schema = model.model_json_schema()
    print(name, list(schema.get("properties", {})), schema.get("additionalProperties"), model.model_config.get("extra"))
PY
```
```text
subagent ['task', 'max_steps', 'sandbox'] False forbid
team_spawn ['name', 'task', 'preset'] False forbid
# 对两份 schema 递归扫键名 model/tier/auto：命中 []
```
```text
# 成员工具表（session/start.tools）
explorer 成员：["read","glob","grep"]   reviewer 成员：["read"]
# 线上工具数（wire.jsonl）
父 24（含 send_message/list_agents/wait_agent/interrupt_agent/team_spawn/team_stop）
explorer 成员 3
# 同一父会话的两个字段口径不同
session/start.tools = 18 项（无 team 工具）
model/request.tools = 24 项（含 team 工具）
```

### 证据 U5a（成员自熔断）· U5b（父先熔断）

> 本轮复跑（2026-12-24T02:2xZ）。产物：`docs/verification/team-model-tiering-uat-evidence/u5/u5a.*`（自熔断）与 `docs/verification/team-model-tiering-uat-evidence/u5/u5b.*`（父先熔断）。
> 用量口径 = `input + cache_read + cache_write + output`（`loop/turn_loop.py:192-199`），与预算判定同源。
> 两条路径的控变量只有 `[team.budget] max_tokens`，提示词与成员任务同形。

```bash
# U5a：max_tokens=60000，成员同一步并行读 6 个大文件（每个 read 显式 limit=200）
#   → 成员自己的账先到 84172，父的账只到 48282
# U5b：max_tokens=50，父第一步就 team_spawn
#   → 父第一步的账就 8870 > 50，成员被取消
jq -r 'select(.type=="turn/end") | "\(.payload.stop_reason) steps=\(.payload.steps)"' <会话日志>
```
```text
# U5a
父   0cf078ca50744671834e0d4274788e16（deepseek-reasoner）model/request ×5
     每步四桶 9015/9116/9311/9913/10927 → 累计 48282 < 60000
     turn/end MODEL_COMPLETED steps=4；turn/end MODEL_COMPLETED steps=1
     tool/result outcome=OK content=成员已创建：bf07a2f68c0c4c9d96cc475f567c165d
成员 bf07a2f68c0c4c9d96cc475f567c165d（deepseek-chat，preset=explorer）model/request ×2
     每步四桶 4558/79614 → 累计 84172 > 60000
     turn/end TEAM_BUDGET_EXCEEDED steps=2
     6 条 tool/result 全 outcome=OK（没有 ABORTED_BEFORE_DISPATCH）
     model/request.model 取值集合 = {{deepseek-chat}}
# U5b
父   23398c48b4754182aa04fca764ccf529（deepseek-reasoner）model/request ×1 累计 8870 > 50
     turn/end TEAM_BUDGET_EXCEEDED steps=1
     tool/result outcome=OK content=成员已创建：231b4404d840417fae2914bf064d7300
成员 231b4404d840417fae2914bf064d7300（deepseek-chat）model/request ×1 累计 4213
     turn/end ABORTED steps=1
     最后一条 tool/result outcome=ABORTED_BEFORE_DISPATCH 正文=取消在派发之前置位，这个调用没有开始：read
     model/request.model 取值集合 = {{deepseek-chat}}
```

### 证据 U6

> 本轮复跑（2026-12-24T02:2xZ）。产物：`docs/verification/team-model-tiering-uat-evidence/u6/`。基线 = `d8cbbade`（本 change 的父提交），
> 另两态是同一分支的 team 关 / team 开。三态同题：「调 `subagent` 让子会话读 `AGENTS.md` 前 3 行」。

```bash
# 三态各起一个宿主，读 /health；再各跑一次普通 subagent
curl -s -H "Authorization: Bearer ..." http://127.0.0.1:<port>/health
```
```text
# 基线 d8cbbade / 本分支 team 关 / 本分支 team 开，三次逐字同
{{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {{"allow_danger_full_access": false, "allow_auto_approval": true, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}}}
```
```text
# 普通 subagent 的结构化回执：三态逐字段同
outcome=OK
payload.subagent = {{"receipt": 1, "child_session_id": "<各态不同>", "status": "ok", "stop_reason": "MODEL_COMPLETED",
                    "turns": 1, "steps": 2, "duration_ms": <各态不同>, "failure_code": null}}
键集 = {{child_session_id, duration_ms, failure_code, receipt, status, steps, stop_reason, turns}}
子会话 turn/end.stop_reason = MODEL_COMPLETED（三态同）
```
```text
# 子会话工具表（session/start.tools）
基线 d8cbbade : 16 项  ["read","write","edit","glob","grep","bash","subagent","skill","exit_plan_mode",
                        "todo","get_todos","get_goal","create_goal","update_goal","memory","memory_write_topic"]
本分支 team 关: 16 项（与基线逐字相同）
本分支 team 开: 22 项（多 send_message/list_agents/wait_agent/interrupt_agent/team_spawn/team_stop）
# Lead 的 session/start.tools：三态都是 18 项（team 开也不含 Team 工具）= ISSUE-1 现象
```
```text
# tool/result 正文（只比模板，不比逐字文案）
三态同为：子会话 <child_session_id> 结束（MODEL_COMPLETED）
          子会话最后的文本：
          <模型正文，天然不可复现>
```
```bash
git grep -n "model/selected" -- src tests    # 无命中
git grep -ho '"[a-z]*/[a-z_]*"' -- src/mini_harness/events src/mini_harness/loop | sort -u
```
```text
"approval/request" "approval/response" "assistant/chunk" "command/done" "command/run" "compaction/summary"
"context/assembled" "error/" "error/abort" "error/context" "error/fence" "error/internal" "error/model"
"error/network" "goal/updated" "memory/loaded" "model/attempt" "model/request" "model/response" "model/retry"
"plan/mode" "present/artifact" "question/answered" "question/asked" "session/end" "session/start" "step/end"
"step/start" "todo/updated" "tool/call" "tool/cancelled" "tool/result" "turn/end" "turn/start" "user/message"
# 三态会话日志的 type 集合逐项相同；没有 model/selected
```

## 证据归档

> 目录：`docs/verification/team-model-tiering-uat-evidence/`（44 个文件，243609 B）。校验：`cd docs/verification/team-model-tiering-uat-evidence && sha256sum -c SHA256SUMS` → 43/43 OK。
> 会话日志按 `.jsonl.gz` 无损归档；每个文件的「解压后 sha256」登记在 `MANIFEST.md`，
> 复核方式 `zcat <file> | sha256sum` 应与其相等。

| 子目录 | 覆盖场次 | 关键文件 |
| --- | --- | --- |
| `u3/` | U3 三例 + host 路径 + 内部码判据 | `u3a|u3b|u3c.config.toml`、`*.stderr.txt`、`*.exit.txt`、`u3host.post-sessions.json`（HTTP 400）、`u3host.post-sessions.http-code.txt`、`u3host.sessions-listing.txt`（空 = 零日志）、`u3-internal-code.pytest.txt` |
| `u5/` | U5a 成员自熔断 / U5b 父先熔断 | `u5a.config.toml`（60000）、`u5a.parent|member.jsonl.gz`、`u5a.summary.json.txt`；`u5b.config.toml`（50）、`u5b.parent|member.jsonl.gz`、`u5b.summary.json.txt`；各自 `command.txt` |
| `u6/` | U6 三态（基线 / team 关 / team 开） | `u6.team-{{on,off}}.config.toml`、`u6.u6base|u6off|u6on.health.json`、`u6.*.{parent,child}.jsonl.gz`、`u6.compare.json.txt`（三态并排）、`u6.event-vocabulary.txt` |

**没有归档的**：U1 / U2 / U4 的会话日志与 `wire.jsonl`。上一轮沙箱已回收，`/tmp/tiering-uat/` 与共享盘均无副本，
无法重建；按要求本轮也没有重跑这三场（见 ISSUE-3 残留）。它们的观察值按 `recorded` 读。
