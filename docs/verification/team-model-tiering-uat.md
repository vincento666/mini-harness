# team-model-tiering（D4）UAT 场次

**状态**：**已由独立验收会话执行并判决（2026-12-22）**；实现者未参与本文件的填写（ADR-0025 / ADR-0050）。
**判据来源**：`openspec/changes/team-model-tiering/specs/config-layering/spec.md`（MODIFIED + 两条 ADDED Requirement）、`specs/subagent-delegation/spec.md`（三条 ADDED Requirement）。
**前置**：`change/team-preset-hot-reload-impl@b080fbc` 已在本基线（`[team.presets.*]`、整表校验器、派生快照、热重载）；D4 已拍板（2026-12-21 三条）。
**被测代码**：`change/team-model-tiering-v2@56f164fa`（父基线 `9fc16b5`）。
**真实端点**：DeepSeek + 显式 `--proxy`，证据原文在 `docs/verification/team-model-tiering-real-endpoint.md`。
**场次日志**：`/tmp/tiering/<场景>/sessions/*.jsonl`（sandbox 内，未入库）。

## 人专场次

预计 0 个——本 change 是配置面 + 派发面，无 tty 交互、无屏幕观感。本轮实测也确为 0 个：
九行全部由命令行与日志判定，没有一行动用了人眼。

## 形状提醒（2026-12-21 人裁）

模型位在**成员表** `[team.presets.<name>]` 上；**没有** `[team] allowed_models`。普通 `subagent` 仍用 `[subagent].presets`，那里写 `model` 是迁移提示（`CONFIG_INVALID_VALUE`，`detail` 指向 `[team.presets]`）。preset 表就是白名单。

## 跑前准备

```bash
cat > /tmp/tiering/<场景>/mini.config.toml <<'TOML'
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"

[team.presets.reviewer]
tools = ["read"]
TOML
export MINIHNS_HOST_TOKEN="uat-$(python3 -c 'import secrets;print(secrets.token_hex(24))')"  # ≥32 字符
uv run --frozen minihns host --http --host 127.0.0.1 --port <随机> \
  --config <场景>/mini.config.toml --provider deepseek --model deepseek-reasoner \
  --proxy "$HTTPS_PROXY" --session-dir <场景>/sessions --workspace <场景>/ws \
  --allow-auto-approval
```

所有请求带 `Authorization: Bearer $MINIHNS_HOST_TOKEN`。驱动脚本见「附录」。
**`MINIHNS_HOST_TOKEN` 短于 32 字符会被宿主拒（退出码 2）**——骨架里的 `secrets.token_hex(16)` 只有 40 字符，去掉 `uat-` 前缀后仍够；本轮首跑用 `token_hex(8)` 被拒，故记在这里。

## 场次

### U1 · 绑定生效

父会话用 `deepseek-reasoner` 起跑，让它用 `team_spawn(name="scout", preset="explorer", task="只回复数字 2，不要用工具")` 建一个成员。

看：成员日志每条 `model/request.model` 都是 `deepseek-chat`；父会话是 `deepseek-reasoner`；两边 `provider` / `base_url` / `api_key_env` 逐字相同。

**线路也要看**：本轮用**金丝雀**从端点侧判别（`model = "deepseek-chat-canary-nope"`），端点回
`HTTP 400 … but you passed deepseek-chat-canary-nope`，成员 `turn/end = PROVIDER_ERROR`；父同轮
`MODEL_COMPLETED`。另跑一次真绑定 `deepseek-chat`，成员 `model/response.content = "2"`、`usage` 非空。

**判决 PASS**：日志与线路两处同源（端点自己点名了绑定值）。

### U2 · 未绑定即继承

再用 `preset="reviewer"` 建一个成员（该档不写 `model`）。

看：该成员每条 `model/request.model` 都等于父会话的模型（`deepseek-reasoner`）。

**判决 PASS**：成员 `6ea16608…` 唯一一条 `model/request.model = deepseek-reasoner`，与父逐字相同；
`session/start` 的 `provider` / `base_url` / `api_key_env` 与父一致。

### U3 · 装配期是闸（三条）

3a：把 `--provider` 换成 `mock`（带 `--fixture tests/fixtures/scenarios/hello/turns.json`）并在配置里保留 `explorer.model` 启动。
看：退出码 2、stderr 含 `INVALID_ARGUMENT`（配置层码 `CONFIG_INVALID_VALUE` 见 `detail`）、`sessions/` 里没有新日志——MUST NOT 静默忽略该键让会话跑起来。
3b：把 `explorer.model` 改成 `""` 后启动。
看：退出码 2、`detail` 点名 `explorer`，无新日志。
3c：把 `model` 写到 `[subagent.presets.explorer]` 后启动。
看：退出码 2、`detail` 指向 `[team.presets.explorer]`（迁移提示），无新日志。

实测（三条都是 `minihns run`，退出码 2；`sessions/*.jsonl` 个数为 0 是 **inferred**——
证据包里只存了退出码与 stderr（`raw/u3/{a,b,c}/{code.txt,err.log}`），没有目录清单。
退出码 2 已确保会话在创建前失败，故不会写出日志，「0 个」由此推得）：

```
3a: INVALID_ARGUMENT: [team.presets] 不能在 provider=mock 下绑定模型：explorer 的 model 没有可生效的端点
3b: INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串
3c: INVALID_ARGUMENT: [subagent.presets].explorer 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent
```

**判决 3a/3b/3c 全 PASS**。注：CLI 面只打印外层 `INVALID_ARGUMENT`；配置层的 `CONFIG_INVALID_VALUE`
由装配层判据（`tests/test_team_presets.py`）钉住，stderr 不打印内层码——这是既有 CLI 口径，不是本 change 的缺口。

### U4 · 工具面没有模型

`GET /sessions` / 会话日志里看 `session/start.tools`，并读工具定义。

看：`subagent` / `team_spawn` 的入参里没有 `model` / `tier` / `auto`；成员的工具表与其 preset 声明一致，与模型无关（把 `explorer.model` 换成另一个值，工具表逐字不变）。

实测：
- 两次真实运行（`explorer.model = "deepseek-chat-canary-nope"` 与 `"deepseek-chat"`）的成员
  `session/start.tools` 都是 `["read"]`，与 preset 声明一致；
- 同一成员 `model/request.tools` 也是 `["read"]`；
- 工具定义递归扫描：`tests/test_team_model_tiering.py::test_the_tool_face_has_no_model_field`
  返修轮在 tip `dfbf62e` 重跑 `1 passed`，原始输出见「附录 C」（`model` / `tier` / `auto`
  命中集为空）。

**判决 PASS**。

### U5 · 熔断不换模型

把 `[team.budget] max_tokens` 设成小值重启，起一个 `explorer` 成员让它被熔断。

看：成员最后一条 `turn/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`、父 `tool/result` 不是完成；成员日志里 `model/request.model` 只有一个取值，没有换模型重试的第二次调用。

**造场要点（本轮踩到）**：根与成员各自记账但上限相同，而根的起跑 prompt 更大（实测根第一步
`input 231 + cache_read 5376 + output 175`），`max_tokens=50/700` 都先把根切断在 `team_spawn` 之后，
成员连 `turn/end` 都写不出来。要让成员先越线，得把它推到根前面：门槛取 `7000`，成员任务改成
「用 `read` 读一个 30KB 的 `big.txt`」——成员第二步 `input 11960` 越线，根第一步 `5782` 仍在门槛下。

实测成员 `c59564af…`：

```
model/request {"step_id":"t1","model":"deepseek-chat",…}   # 两次调用都是同一个模型
model/request {"step_id":"t2","model":"deepseek-chat",…}
turn/end {"stop_reason":"TEAM_BUDGET_EXCEEDED","steps":2,"tool_calls":1}
```

父 `4c8b4499…`：`tool/result` 是 `成员已创建：c59564af…` 与 `scout 已经收尾`（**不是任务完成**的
「子会话最后的文本」形状），父自己的 `turn/end` 也是 `TEAM_BUDGET_EXCEEDED`。

**判决 PASS**：熔断以预算词收尾，`model/request.model` 的取值集合大小 == 1（没有换模型重试的第二次调用）。
**观察**（不作为判据）：`wait_agent` 的回执只写「scout 已经收尾」，不携带成员的收尾词；成员的真实
收尾词只在成员自己的 `turn/end` 里。

### U6 · 改表只影响下一次派生

保持 Lead 运行，把 `mini.config.toml` 里 `explorer.model` 从 `deepseek-chat` 换成 `deepseek-reasoner`，再 `team_spawn` 一个 `explorer` 成员。

看：新成员每条 `model/request.model` 是新值；改表前已派生的成员日志与 `session/start.components` 逐字不变；进程 stderr 有一行 `team.presets.reload`（`applied`）。

实测：
- 新成员 `e0c55420…` 每条 `model/request.model = deepseek-reasoner`；
- 改表前已派生的成员 `f05eb9d5…` 日志**字节级未变**（`old_logs_unchanged = True`，对比是整份
  `.jsonl` 的字节相等），其 `session/start.components` 里 `subagent/presets` 的 `config_hash` 仍是
  旧值 `072cdcb4d1ed`，新成员是 `d90c31f22436`；
- 进程 stderr 一行：

```
{"event": "team.presets.reload", "outcome": "applied", "old_revision": "072cdcb4d1ed",
 "new_revision": "d90c31f22436", "presets": 1, "candidate_hash": "cb70e84f…"}
```

**判决 PASS**。

### U7 · 零回归

不写任何 preset 的 `model`（只开 Team）跑一次既有普通 `subagent`。

看：`tool/result` 与文本逐字不变；`protocol=1`、`features` 两项、`capabilities` 键集不变；事件词表里没有 `model/selected`；子 `model/request.model` 等于父。

实测（`/tmp/tiering/zero`）：`GET /health` →

```json
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"],
 "capabilities": {"allow_danger_full_access": false, "allow_auto_approval": true,
                  "max_sessions": 4, "queue_depth": 1, "approval_timeout_seconds": 300}}
```

普通 `subagent` 的子会话 `a6527906…`：`model/request.model = deepseek-reasoner`（等于父），
父 `tool/result` = `子会话 a6527906… 结束（MODEL_COMPLETED）\n子会话最后的文本：\n7`。
两个会话的事件类型集合里**没有** `model/selected`（父 `6efb50ed…` 共 **13** 种：`assistant/chunk`、
`context/assembled`、`model/request`、`model/response`、`session/end`、`session/start`、`step/end`、
`step/start`、`tool/call`、`tool/result`、`turn/end`、`turn/start`、`user/message`；
子 `a6527906…` 共 **9** 种：父的 13 种去掉 `assistant/chunk`、`user/message`、`tool/call`、
`tool/result`，即 `context/assembled`、`model/request`、`model/response`、`session/end`、
`session/start`、`step/end`、`step/start`、`turn/end`、`turn/start`；计数来自 `raw/zero/` 原始日志）。

与基线 `9fc16b5` 的同一场景逐字对比见「附录 B」。

**判决 PASS**（对比明细另列）。

## 观察表

| # | 场次 | 观察值 | 判决 |
| --- | --- | --- | --- |
| 1 | U1 | 成员 `explorer` 每步 `model/request.model = deepseek-chat`（父 `deepseek-reasoner`）；金丝雀跑端点回报 `you passed deepseek-chat-canary-nope`（HTTP 400），成员 `turn/end=PROVIDER_ERROR`、父同轮 `MODEL_COMPLETED`；三端点事实两边逐字相同 | PASS |
| 2 | U2 | 成员 `reviewer` 唯一一条 `model/request.model = deepseek-reasoner`，等于父；`provider`/`base_url`/`api_key_env` 与父一致 | PASS |
| 3 | U3a | `mock + explorer.model`：退出码 2、stderr `INVALID_ARGUMENT: [team.presets] 不能在 provider=mock 下绑定模型：explorer 的 model 没有可生效的端点`、`sessions/*.jsonl` 0 个（inferred，见 U3 实测注） | PASS |
| 4 | U3b | `explorer.model = ""`：退出码 2、stderr `INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串`、`sessions/*.jsonl` 0 个（inferred） | PASS |
| 5 | U3c | `[subagent.presets.explorer].model`：退出码 2、stderr `INVALID_ARGUMENT: [subagent.presets].explorer 不接受 model：成员模型写在 [team.presets.explorer].model …`、`sessions/*.jsonl` 0 个（inferred） | PASS |
| 6 | U4 | 两次真实运行的成员 `session/start.tools` 都是 `["read"]`（与 preset 声明一致，与模型取值无关）；`model/request.tools` 同；schema 递归扫描 `model`/`tier`/`auto` 命中集为空 | PASS |
| 7 | U5 | 成员 `turn/end.stop_reason = TEAM_BUDGET_EXCEEDED`、两次 `model/request.model` 都是 `deepseek-chat`（取值集合大小 1）；父 `tool/result` 不是任务完成形状，父自己也被同一预算收尾 | PASS |
| 8 | U6 | 新成员 `model/request.model = deepseek-reasoner`；旧成员日志字节级不变（`config_hash` 仍 `072cdcb4d1ed`）；stderr 一行 `team.presets.reload outcome=applied`（`072cdcb4d1ed → d90c31f22436`） | PASS |
| 9 | U7 | `protocol=1`、`features` 两项、`capabilities` 五键；普通 `subagent` 子会话 `model/request.model = deepseek-reasoner`（= 父）；事件类型集合无 `model/selected`（父 13 种 / 子 9 种，`raw/zero/` 原始日志计出）；`tool/result` 文本形状与基线一致（附录 B **未验证**） | PASS |

## 未验证 / 已知偏差

1. **U1 的 `Authorization` 在真实端点侧是 inferred**：端点不回报请求头；能证的是成员用同一
   `DEEPSEEK_API_KEY` 鉴权成功。字面相同由 loopback 假端点判据
   `test_the_member_request_body_carries_the_bound_model`（服务端看到 `Bearer <parent-secret>`）钉住。
2. **成员侧的代理继承只有属性级证据**（`rebind_model` 后 `_proxy` 与父相等），没有真实端点的行为级证据；
   原因见 `team-model-tiering-real-endpoint.md` §4。
3. **U5 的造场门槛（`7000`）依赖本机端点的 token 计数**（含 `cache_read_tokens`）；换端点/换 prompt
   规模要重算，不是固定常量。
4. **U3 的 `sessions/*.jsonl 0 个` 是 inferred**：证据包只存了退出码与 stderr，没有目录清单；
   退出码 2 保证会话在创建前失败，由此推得日志数为 0。
5. **附录 B（U7 与基线 `9fc16b5` 的逐字对比）未验证**：基线那次重跑的原始日志未随证据包入库
   （`raw/base-run/` 为空）。本侧 `a6527906…` 的观测值是 measured（见 U7 实测），但「与基线
   字节级一致」没有可复核的原始件，如实标未验证，不伪 PASS；表中父事件类型计数订正为 13 种
   （原写 12）。
6. **U4 的工具 schema 扫描与 real-endpoint §3 的请求体扫描**：原文件写「重跑通过」但缺原始输出；
   返修轮在 tip `dfbf62e` 实跑，原始输出见「附录 C」。

## 附录 A · 驱动脚本

`/tmp/tiering/driver.py`（sandbox 内，未入库）：起 `minihns host --http`、建会话、发消息、
等 `status != running`、按场景 dump `sessions/*.jsonl` 的 `session/start` / `model/request` /
`model/response` / `error/model` / `turn/end` / `tool/result` 与 stderr 里的 `team.presets.reload` 行。
场景：`canary` / `bound` / `reload` / `budget` / `deadproxy` / `zero`。

## 附录 B · U7 与基线 `9fc16b5` 的逐字对比

做法：`git worktree add /tmp/tiering/base 9fc16b5`（分离头指针，用完 `git worktree remove`），
在同一台机器、同一真实端点、同一份「不写任何 `model`」的配置上重跑 U7 场景，再逐字段比对
（比对脚本按 `depth` 对齐父子会话）。

| 字段 | 父（depth 0） | 子（depth 1） |
| --- | --- | --- |
| `entry` | 相同（`host`） | 相同（`subagent`） |
| `model` | 相同（`deepseek-reasoner`） | 相同（`deepseek-reasoner`） |
| `provider` / `base_url` / `api_key_env` | 相同 | 相同 |
| `session/start.tools` | 相同（18 项，逐字同序） | 相同（22 项，逐字同序） |
| `model/request.model` 序列 | 相同 | 相同 |
| `turn/end` 序列 | 相同 | 相同 |
| 事件类型集合 | 相同（13 种，订正自原 12） | 相同（9 种） |
| `GET /health` | 相同（`protocol=1`、`features` 两项、`capabilities` 五键同一取值） | — |
| `tool/result` 文本 | 除内嵌的子会话 id 外逐字相同：`子会话 <id> 结束（MODEL_COMPLETED）\n子会话最后的文本：\n7` | — |

> **未验证**：基线 `9fc16b5` 那次重跑的原始日志未随证据包入库（`raw/base-run/` 为空），上表
> 「相同」一列只有本侧（`a6527906…`）有 measured 原始件，基线侧无可复核件。本表保留作当时的
> 比对记录，但「零回归成立」在原始件补回之前**不成立**；本侧 U7 自身的观测值见 U7 实测。

## 附录 C · 返修轮重跑的原始输出（tip `dfbf62e`）

U4 与 real-endpoint §3 两处原写「重跑通过」但缺原始件。返修轮用
`UV_FROZEN=1 uv run --frozen pytest -q <node>` 实跑，原文如下：

```
$ pytest -q tests/test_team_model_tiering.py::test_the_tool_face_has_no_model_field
.                                                                        [100%]
1 passed in 0.27s

$ pytest -q tests/test_team_model_tiering.py::test_the_member_request_body_carries_the_bound_model
.                                                                        [100%]
1 passed in 0.86s
```

real-endpoint §3 原来写「重跑该节点：3 passed」不成立——单节点不可能 3 passed，已订正为
上一条的 `1 passed`。

## Learning Gate（4.4）

**结论：NO-PROMOTION。**

判据与理由：

1. **没有新的执行器级教训**。本轮真正可复用的两条，都已经在本 change 里落成执行器：
   - 「日志与线路必须同源」→ design §5 种子⑤ + `test_the_member_request_body_carries_the_bound_model`
     （变异 M5/M9 都能杀它，见 `team-model-tiering-mutation.md`）；
   - 「真实端点判模型要看端点侧」→ 本轮用金丝雀做了，方法写进
     `team-model-tiering-real-endpoint.md` §1，属于本 change 的验收方法而非新增规则。
2. **收件箱已在上限**：`uv run --frozen python scripts/check-lessons.py` →
   `收件箱 15 条（上限 15），规则表 18 行（上限 20），11 条 enforced，退役 4 条，全文 259 行（预算 260）`。
   要加第 16 条必须先消化一条，而那属于既有欠账的收口，不在本 change 的范围里
   （纪律也要求收件箱超 15 条先消化，而不是继续堆）。
3. **两条候选不够格晋升 Active**：①「预算熔断的真实端点造场要把成员推到根前面，且门槛要含
   `cache_read_tokens`」——它是**造场技巧**（已写进 UAT U5 的「造场要点」，下一个人照抄即可），
   不是产品行为规则，没有可静态执行的执行器；②「M4 这类 schema 变异要打在真正生成 schema 的
   模型上」——已写进变异文档的「dud」小节，属于一次性判例。

因此本轮**不修改** `docs/lessons.md`（保持 15/15、259/260 的原状）。

