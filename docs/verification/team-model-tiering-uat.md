# team-model-tiering（Phase 3）UAT 场次

**状态**：**已由独立会话判决（2026-12-24）：整体 ISSUES，见文末「独立判决」**（骨架在 propose 时立，ADR-0025 / ADR-0050）。执行者与判决者都不得是实现者。
**判据来源**：`openspec/changes/team-model-tiering/specs/config-layering/spec.md`（REMOVED 1 条 + ADDED 4 条）、`specs/subagent-delegation/spec.md`（ADDED 3 条）。
**前置**：C-10 已合入（有 `team_spawn`）、C-08 已合入（预算词在 `stop_reason` 词表里）、D4 已拍板（2026-12-21 三条：preset 表即白名单 / mock 下写 `model` 直接失败 / 非法模型在装配期拒绝）。
**形状**：模型位在**成员表** `[team.presets.<name>]` 上，**没有** `[team] allowed_models`；普通 `subagent` 仍用 `[subagent].presets`，那里写 `model` 是迁移提示（`CONFIG_INVALID_VALUE`）。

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

## 场次

### U1 · 绑定生效

父会话用 `deepseek-reasoner` 起跑，让它用 `team_spawn(name="scout", preset="explorer", task="读 AGENTS.md 首段并复述")` 建一个成员。

看：成员日志每条 `model/request.model` 都是 `deepseek-chat`；父会话是 `deepseek-reasoner`；两边 `provider` / `base_url` / `api_key_env` 逐字相同。

### U2 · 未绑定即继承

用配置里的 `reviewer`（不写 `model`）建一个成员：`team_spawn(name="scout", preset="reviewer", task="读 AGENTS.md 首段并复述")`。

看：该成员每条 `model/request.model` 等于父会话的模型。

### U3 · 旧键上的模型位是硬失败

把配置改成只写 `[subagent.presets.explorer] model = "deepseek-chat"`（`[team.presets.explorer]` 去掉 `model`）后启动。

看：退出码 2、stderr 含 `CONFIG_INVALID_VALUE`、`detail` 指向 `[team.presets.explorer]`、`/tmp/tiering-uat/sessions` 里没有新日志。

### U4 · 工具面没有模型

`GET /sessions` / 会话日志里看 `session/start.tools`，并读工具定义。

看：`subagent` / `team_spawn` 的入参里没有 `model` / `tier` / `auto`；成员的工具表与其 preset 声明一致，与模型无关。

### U5 · 熔断不换模型

把 `[team.budget] max_tokens` 设成很小的值（如 50）重启，起一个成员让它被熔断。

看：成员最后一条 `turn/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`、父 `tool/result` 不是完成；成员日志里 `model/request.model` 只有一个取值，没有换模型重试的第二次调用。

### U6 · 零回归

不写 `[team.presets.*].model`（只开 Team）跑一次既有普通 `subagent`。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 键集不变；事件词表里没有 `model/selected`。

## 观察表

> 本表只填「观察值」。**「判决」列留空**，由独立会话判决。
> 执行事实：分支 `uat/team-model-tiering`，基线 `aea1260`，2026-12-24T01:06Z–01:22Z，真实端点
> `api.deepseek.com` + 真实 `DEEPSEEK_API_KEY`；宿主命令按上文「跑前准备」，模型名用
> `deepseek-chat` / `deepseek-reasoner`（端点 `/models` 只列 `deepseek-flash` / `deepseek-v4-pro`，
> 这两个名字是别名，端点实测接受，响应 `model` 一律回 `deepseek-flash`）。
> 证据标注：`measured` = 本次原始输出可复核；`inferred` = 由代码/输出推断；`guess` = 未验证猜测。
> 原始输出见下文 §证据 U1–U6；会话日志在 `/tmp/tiering-uat/sessions*/`（沙箱临时目录，不随分支保留）。

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | **measured**：父会话 `0ae063669bd841d1923edc583bfe7dc7`（`--model deepseek-reasoner` 起跑）`session/start.model=deepseek-reasoner`，四条 `model/request.model`（U1 轮 2 条 + U2 轮 2 条）全为 `deepseek-reasoner`；成员 `b72518c4b2ab4033ac356e384895c12e`（`team_spawn preset=explorer`）`session/start.model=deepseek-chat`、`parent_session_id=0ae06366…`，2 条 `model/request.model` 全为 `deepseek-chat`；两边的 `provider=deepseek` / `base_url=https://api.deepseek.com` / `api_key_env=DEEPSEEK_API_KEY` 逐字相同；成员 `session/start.tools=["read","glob","grep"]`。<br>**measured（附加观测）**：同一场景把 `base_url` 指向本地记录反代再转真实 `api.deepseek.com`（凭据仍是真实 `DEEPSEEK_API_KEY`）时，成员那 2 次**线上请求体** `model=deepseek-reasoner`（即父模型），日志里记的 `deepseek-chat` 没有出现在任何线上请求体里。<br>原始输出见 §证据 U1 | **符合（非缺陷，P4 欠账）**。四项判据 measured 全中，且与代码逐点一致：有绑定时只替换子 `endpoint.model`、provider 沿用父实例（`src/mini_harness/tools/subagent.py:228-231`、`:362`）。附加观测「线上请求体发父模型」= **规格如此**：delta `specs/subagent-delegation/spec.md:34-35`、`:45` 明写 `rebind_model` 随 P4、线路仍发父模型、MUST NOT 读成请求体已生效；`tasks.md` 2.5 亦标未实现。代价是「日志说 chat、线路发 reasoner」双真相，与 design §2.2「两处必须同源」方向相反 → 归档门禁不通过，见文末整体结论。 |
| 2 | U2 | **measured**：同一父会话下成员 `ca7d2164f043461da2ec81758ed1e08e`（`team_spawn preset=reviewer`，配置里该 preset 未写 `model`）`session/start.model=deepseek-reasoner`（= 父模型），2 条 `model/request.model` 均为 `deepseek-reasoner`；`provider` / `base_url` / `api_key_env` 与父逐字相同；`session/start.tools=["read"]`。<br>原始输出见 §证据 U2 | **符合**。成员 `session/start.model` 与 2 条 `model/request.model` 都等于父的 `deepseek-reasoner`，三事实逐字同，`session/start.tools=["read"]` 与 `reviewer` 声明一致；与代码一致（`model is None` 时 `endpoint` 原样取父，`src/mini_harness/tools/subagent.py:228-231`）。 |
| 3 | U3 | **measured**（按文档字面配置：`[subagent.presets.explorer]` 只写 `model`、不写 `tools`）：`minihns host` **正常启动**（stderr `host 监听 http://127.0.0.1:7841`，60 s 未自行退出，`timeout` 以 124 收尾），`POST /sessions` 回 `400`、`code=INVALID_ARGUMENT`、`detail=[subagent.presets.explorer].tools 必须是字符串数组`。<br>**measured**（补上 `tools` 后再写 `model`，`minihns run`）：退出码 **2**；stderr 原文 `INVALID_ARGUMENT: [subagent.presets.explorer] 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent`；`sessions-u3b/` 里没有新日志。<br>**measured**：stderr 全文没有 `CONFIG_INVALID_VALUE` 字样（CLI 把配置失败统一印成 `INVALID_ARGUMENT`）；`tests/test_team_presets.py::test_a_model_on_the_legacy_table_is_a_migration_hint` 断言的内部码是 `CONFIG_INVALID_VALUE`，与本条 detail 逐字相同。<br>**measured**：`minihns host` 的启动期不校验该键，错误暴露在创建会话时（见本条第一段）。<br>原始输出见 §证据 U3 | **部分符合：实现合规格，文档预期与场次配置有缺陷**。实质判据成立（退出码 2、无新日志、`detail` 指向 `[team.presets.explorer]`、旧键未被静默接受），判决方在无端点下复现同一三态：`[subagent.presets.explorer]` 只写 `model` → `…tools 必须是字符串数组`；写 `tools` 再写 `model` → `INVALID_ARGUMENT: …不接受 model：成员模型写在 [team.presets.explorer].model…`；`tier` → `…里有未知的键：tier`，三者均 exit 2、零日志。三处定性：①「stderr 含 `CONFIG_INVALID_VALUE`」= **文档预期过时**——主规格配置面在 CLI 上一律印 `INVALID_ARGUMENT`（`openspec/specs/config-layering/spec.md:36`、`:104`），design §4.3 同口径，delta 的 mock 场景自己也括注「CLI 面上是 `INVALID_ARGUMENT`」；②「host 启动期不校验」= **规格如此**——host 没有进程级装配点，校验落在 `POST /sessions` 的装配里（`src/mini_harness/session/host.py:1357`），400 且零日志满足「会话开始之前」；③ 场次配置本身非法（缺 `tools`）= **文档缺陷**：`_preset_entries` 先校 `tools`（`src/mini_harness/config/assembly.py:140-142`）后校 `model`（`:179-190`），字面配置撞不到迁移提示；delta 的同名场景 WHEN 同样缺 `tools`，需一并补。 |
| 4 | U4 | **measured**：`SubagentArgs.model_json_schema()` 的 `properties=[task,max_steps,sandbox]`、`TeamSpawnArgs` 的 `properties=[name,task,preset]`；两者 `additionalProperties=false` 且 `model_config.extra=forbid`；对两份 schema 递归扫键名 `model` / `tier` / `auto`，命中 **0** 条。<br>**measured**：`agent_preset` 只在部署配了 `[subagent].allowed_presets` 时由 `_args_model` 动态加入（`src/mini_harness/tools/subagent.py:497-511`）；本场次配置未配，故 schema 里没有该字段。<br>**measured**：成员 `session/start.tools` 与 preset 声明逐字一致（explorer `["read","glob","grep"]`、reviewer `["read"]`）；线上实际工具数（记录反代 `tools_count`）：父 24、explorer 成员 3。<br>**measured（口径差异）**：父 `session/start.tools` 只有 18 项、**不含** team 工具，而同一会话 `model/request.tools` 有 24 项、含 `send_message` / `team_spawn` 等 6 个 team 工具。<br>原始输出见 §证据 U4 | **符合（附 1 条既有缺陷，不属本 change）**。判决方独立复扫：`subagent` 属性 `{task,max_steps,sandbox}`、`team_spawn` 属性 `{name,task,preset}`，两者 `additionalProperties=false`、`extra=forbid`，递归命中 `model` / `tier` / `auto` = 0；`agent_preset` 只在部署配了白名单时动态加入（`src/mini_harness/tools/subagent.py:497-511`）；成员工具表与 preset 声明逐字一致（explorer 3 项、reviewer 1 项）。口径差异（父 `session/start.tools` 18 项 vs 线上 24 项）判 **既有缺陷、不属本 change 白名单**：`start_session` 在挂 Team 工具之前就用未接线的 env 写日志（`src/mini_harness/session/host.py:1368` 早于 `:1305-1312` 的 `with_team`，实现见 `src/mini_harness/components.py:541-557`），由 C-07/C-10 引入，见文末 ISSUE-1。 |
| 5 | U5 | **measured**（`max_tokens=50`）：父 `28c915443a0d4df28ed324f630fdbebc` `turn/end.stop_reason=TEAM_BUDGET_EXCEEDED`（`steps=1`，1 条 `model/request`）；父 `tool/result` `outcome=OK`、`content=成员已创建：fde370e2f586407584223c0b7210a823`；成员 `fde370e2…` 的 `model/request` 只有 1 条（`model=deepseek-reasoner`），`turn/end.stop_reason=ABORTED`，其 `read` 结果为 `ABORTED_BEFORE_DISPATCH`。<br>**measured**（`max_tokens=12000`）：父 `8165e7b3…` 2 条 `model/request`，`turn/end=TEAM_BUDGET_EXCEEDED`（两步累计 8866+8981=17847 > 12000）；成员 `a45d200b…` 仍为 `ABORTED`（1 条 `model/request`）。<br>**measured**（`max_tokens=20000`，任务让成员多步读 8 个文件）：成员 `4d7aae7c…` `turn/end.stop_reason=TEAM_BUDGET_EXCEEDED`（两步累计 4443+24373=28816 > 20000），其 `model/request` 2 条取值全为 `deepseek-reasoner`；父 `79aff8af…` 的 `tool/result` 仍是 `OK / 成员已创建：4d7aae7c…`，随后父收到来源 `kind=agent` 的成员收尾消息（正文含 `status=io_failed；stop_reason=TEAM_BUDGET_EXCEEDED`），父首轮 `turn/end=MODEL_COMPLETED`、第二轮 `turn/end=FENCE_DENIED`（该轮 `bash` 被围栏拒）。<br>**measured**：三份额度下成员日志里 `model/request.model` 都只有 1 个取值，没有换模型的第二次调用。<br>原始输出见 §证据 U5 | **部分符合：模型轴全中，场次判据需拆两条路径**。delta 的实质判据（熔断不换模型）三档全中：成员日志 `model/request.model` 只有一个取值、无第二次换模型调用。分歧判 **规格如此**：`成员 turn/end == TEAM_BUDGET_EXCEEDED` 只在 `max_tokens=20000`（成员自己烧穿）成立；`50` / `12000` 是父先熔断 → 取消传播 → 成员 `ABORTED`，正是主规格既定语义（`openspec/specs/subagent-delegation/spec.md:101-108`「取消传播到子会话…子会话 SHALL 按 ABORTED 收尾」、`:343-346`），非实现缺陷。文档场次未区分「父先熔断 / 成员自熔断」两条路径 = **文档缺陷**（缺控制变量）。「父 `tool/result` 不是完成」实测为创建回执 `OK / 成员已创建：…`，不是完成 → 成立。 |
| 6 | U6 | **measured**：`/health` 三处（`main@dd45448`、本分支 team 开、本分支 team 关）均为 `protocol=1`、`features=["delta","chunks"]`、`capabilities` 键集 `{allow_danger_full_access, allow_auto_approval, max_sessions, queue_depth, approval_timeout_seconds}`。<br>**measured**：`git grep -n "model/selected" -- src tests` 无命中；三份日志的事件类型集合内也没有 `model/selected`，集合与 `main` 相同。<br>**measured**：普通 `subagent` 的子会话工具表：`main` 16 项、本分支 team 关 16 项（逐字相同）、本分支 team 开 24 项（多 6 个 team 工具）。<br>**measured**：`subagent` 的 `tool/result` 措辞与 `main` 不同——`main` 直接回子会话原文（以「AGENTS.md 前 3 行原样如下…」开头），本分支为「子会话 <session id> 结束（MODEL_COMPLETED）」+ 换行 +「子会话最后的文本：」+ 原文；本分支「team 开」与「team 关」两次的措辞逐字同形。<br>**measured**：三次运行的模型文本互不相同（逐字不相等），故「文本逐字不变」在本场次取不到相等样本。<br>原始输出见 §证据 U6 | **部分符合：形状面符合，文本面判据不可执行**。形状面 measured 全中且与代码一致：`protocol=1`、`features` 两项、`capabilities` 五键、`git grep model/selected` 无命中（判决方复核：`src` 里 `model/*` 只有 `model/attempt` / `model/request` / `model/response` / `model/retry`）、team 关的子工具表 16 项与 `main` 逐字同。文本面判 **无法判定**：① 基线选错——`main..aea1260` 相隔 361 个提交，`tool/result` 措辞差异来自 exp 侧 `59ee287` / `828cdaf`（`git diff d8cbbad aea1260 -- src/mini_harness/tools/subagent.py` 未触 `_receipt`），不在本 change 的 diff 内；② 模型自然语言本就不能逐字复现（本场次三次互不相等，文档已注明），判据应钉事件与结果字段。同分支「team 开 vs team 关」措辞逐字同形 → 「本 change 未改措辞」这一半成立。 |

## 独立判决

> 判决者：独立会话（未参与执行）。依据：本文件记录的观察值与证据 + 只读复核（读规格 / 读码 / 本地无端点复现）。
> 执行方的措辞未被当作结论；可本地复现的项（U3 退出码与措辞、U4 schema 扫描、U6 事件词表）已自行复现。

### 整体结论：**ISSUES**

不判 PASS：判据本身有三处文档缺陷（U3 / U5 / U6 的场次设计与预期口径），修完必须复跑受影响场次；且原始证据未随分支保留、`measured` 标注不可复核。
不判 BLOCKED：三条已知不一致全部定性完毕（都不是本 change 的实现缺陷），U1 / U2 / U4 与 U5 的模型轴已可判。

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

1. **U3 场次**：`[subagent.presets.explorer]` 必须带 `tools`；「stderr 含 `CONFIG_INVALID_VALUE`」改成「内部码 `CONFIG_INVALID_VALUE`、CLI 面印 `INVALID_ARGUMENT`」；delta 的同名场景 WHEN 也缺 `tools`，一并补。
2. **U5 场次**：拆成「成员自熔断」与「父先熔断」两条，各自写预期 `stop_reason`（前者 `TEAM_BUDGET_EXCEEDED`，后者取消传播 `ABORTED`）。
3. **U6 场次**：基线改为本 change 的父提交（`d8cbbad`）而不是 `main@dd45448`（相隔 361 个提交）；「文本逐字不变」改为钉事件类型与结果字段。
4. **证据归档**：原始会话日志与 `wire.jsonl` 只在 `/tmp`，未随分支保留，`measured` 不可复核。复跑时把关键 `jq` 输出与 `wire.jsonl` 落到 `docs/verification/team-model-tiering-uat-evidence/` 并附 `SHA256SUMS`。

### 问题单

- **ISSUE-1（中，另开 change，不属本 change 白名单）**：Lead 会话 `session/start.tools` 漏掉 6 个 Team 工具（日志 18 项，线上请求 24 项），日志不再是工具面的唯一真源（不变量 A / F）。根因：`session/host.py:1368` 先用未接线的 env 写 `session/start`，`:1305-1312` 之后才 `with_team`。证据：本文件 U4「口径差异」、U6「team 开 24 项」。由 C-07/C-10 引入，非本 change 回归。
- **ISSUE-2（低，文档面）**：本文件 4 处需修（见上「需修」）——UAT 场次与预期口径必须与主规格 CLI 面口径、取消语义、正确基线对齐后才能复跑出可归档的证据。
- **ISSUE-3（低，证据面）**：本轮 `measured` 标注缺少可复核的原始日志归档（`/tmp` 已随沙箱丢失）。

### 归档门禁现状（供人裁）

`tasks.md` 的 2.1 / 2.2 / 2.5 / 3.1 / 3.2 / 3.3 未勾（判据随 P4），4.1–4.5 未做；U1 的「日志 / 线路双真相」未消。**本 change 不得归档，不得合入 `exp` / `main`，不得 promote。** 本判决只动本文档，未改产品代码、未勾 `tasks.md`、未合并任何分支。

## 证据

> 下列命令在本分支工作区（HEAD `aea1260`）执行；`sessions*/` 是本轮各自独立的 `--session-dir`。
> `jq` 过滤会话日志的通用写法：
> `jq -c 'select(.type=="model/request") | {model:.payload.model, provider:.payload.provider, base_url:.payload.base_url, api_key_env:.payload.api_key_env}' <log>`

### 证据 U1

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

```text
session/start（成员 ca7d2164f043461da2ec81758ed1e08e）
{"model":"deepseek-reasoner","parent":"0ae063669bd841d1923edc583bfe7dc7","tools":["read"]}
model/request.model = deepseek-reasoner ×2；provider=deepseek；base_url=https://api.deepseek.com；api_key_env=DEEPSEEK_API_KEY
turn/end.stop_reason = MODEL_COMPLETED
```

### 证据 U3

```bash
# (a) 文档字面配置：只有 model、没有 tools，起 host
uv run --frozen minihns host --http --port 7841 --config /tmp/tiering-uat/u3.config.toml \
  --provider deepseek --model deepseek-reasoner --session-dir /tmp/tiering-uat/sessions-u3 ...
# → stderr: host 监听 http://127.0.0.1:7841   （60 s 后被 timeout 杀掉，exit 124）
curl -s -X POST http://127.0.0.1:7841/sessions -H "Authorization: Bearer ..." -d '{}'
```
```text
{"error": {"code": "INVALID_ARGUMENT", "detail": "[subagent.presets.explorer].tools 必须是字符串数组"}}
# sessions-u3/ 只有 . 与 ..，无日志
```
```bash
# (b) 补上 tools 后再写 model，跑 run
uv run --frozen minihns run --config /tmp/tiering-uat/u3b.config.toml \
  --provider deepseek --model deepseek-reasoner -p "说 hi" \
  --session-dir /tmp/tiering-uat/sessions-u3b --workspace /tmp/tiering-uat/ws
```
```text
EXIT=2
stderr: INVALID_ARGUMENT: [subagent.presets.explorer] 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent
sessions-u3b/ 无新日志
# 加 --events jsonl 亦同（stderr 同上，stdout 空）
```

### 证据 U4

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

### 证据 U5

```bash
# 三档额度各起一个宿主（配置见 u5/u5b/u5c.config.toml），同一句 team_spawn 触发成员
jq -r 'select(.type=="turn/end" or .type=="session/end") | "\(.type) \(.payload.stop_reason)"' <各会话日志>
```
```text
# max_tokens=50：父 28c915443a0d4df28ed324f630fdbebc / 成员 fde370e2f586407584223c0b7210a823
父 model/request ×1；turn/end TEAM_BUDGET_EXCEEDED steps=1
父 tool/result outcome=OK content=成员已创建：fde370e2f586407584223c0b7210a823
成员 model/request ×1（deepseek-reasoner）；read → outcome=ABORTED_BEFORE_DISPATCH；turn/end ABORTED steps=1
# max_tokens=12000：父 8165e7b3bdfd4aebb045426769a762f0 / 成员 a45d200bb0f54ab3b86988453407fd60
父 model/request ×2（step1 157+8576+133=8866；step2 195+8704+82=8981 → 累计 17847 > 12000）；turn/end TEAM_BUDGET_EXCEEDED steps=2
成员 model/request ×1；turn/end ABORTED steps=1
# max_tokens=20000：父 79aff8af93334f02ad11723c0381f0bb / 成员 4d7aae7cb7494a528bb6e1a4d141733b
成员 model/request ×2（step1 3351+768+324=4443；step2 9666+4352+10355=24373 → 累计 28816 > 20000）；turn/end TEAM_BUDGET_EXCEEDED steps=2
父 tool/result outcome=OK content=成员已创建：4d7aae7cb7494a528bb6e1a4d141733b
父 user/message source={"kind":"agent","from_session_id":"4d7aae7cb7494a528bb6e1a4d141733b","from_name":"scout"}
  正文：成员 scout 收尾：status=io_failed；stop_reason=TEAM_BUDGET_EXCEEDED…
父 turn/end 首轮 MODEL_COMPLETED steps=2、次轮 FENCE_DENIED steps=1
```

### 证据 U6

```bash
curl -s -H "Authorization: Bearer ..." http://127.0.0.1:<port>/health
```
```text
# main@dd45448 / 本分支 team 开 / 本分支 team 关，三次同形
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": true, "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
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
```
```text
# 子会话工具表（session/start.tools）
main（无配置）：16 项 ["read","write","edit","glob","grep","bash","subagent","skill","exit_plan_mode","todo","get_todos","get_goal","create_goal","update_goal","memory","memory_write_topic"]
本分支 team 关：同上 16 项（逐字相同）
本分支 team 开：24 项（多 send_message/list_agents/wait_agent/interrupt_agent/team_spawn/team_stop）
# 普通 subagent 的 tool/result 首行
main：`AGENTS.md` 前 3 行原样如下。其中第 2 行为空行：
本分支 team 开 / team 关：子会话 <session id> 结束（MODEL_COMPLETED）／子会话最后的文本：
# 父会话最终文本：三次运行的措辞与结构互不相同（逐字不相等），只能比事件与结果字段
main / 本分支 team 开 / 本分支 team 关 三次都调用了 subagent 且子会话 MODEL_COMPLETED
```
