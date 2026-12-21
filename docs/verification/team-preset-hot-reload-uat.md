# team-preset-hot-reload：UAT 观察表（独立执行）

> **状态**：已执行（2026-12-21），三态结论 **ISSUES**。
> **执行者**：测试工程师（独立代理、新会话、只读、非实现者）。**判决者**：同上——本 change 无 tty 交互与屏幕观感场次，故未升级到人；这是一次「agent 代跑 + agent 判」的流程事实，按 ADR-0025 的口径在此明写。
> **被测**：`change/team-preset-hot-reload-impl` @ `b080fbc4e2efaf7b75cad826cc5e348f183989ee`（两笔：`c81ff28` O1 配置源、`b080fbc` 热重载）。
> **基线**：`exp/agent-team-0.1.5` @ `7df16aa3af6a44b6445040aef1b7b59545e55761`。
> 规格判据来源：`openspec/changes/team-preset-hot-reload/specs/{config-layering,subagent-delegation}/spec.md`；场次骨架为本文件的前一版。
> 未改产品代码、未推送任何分支（含 exp）；`/tmp/uat-impl` 与 `/tmp/uat-base` 两个工作树在收尾时 `git status --short` 均为空。

## 一、结论（先行）

**ISSUES**：热重载的功能语义逐条成立（新派生用新表、旧成员与 Lead 冻结、整表拒绝、授权冻结、touch 零行、默认关零回归、真实端点派生通过），但有 3 项与**判据字面**不符，其中 1 项与本次 UAT 任务书明写的验收口径直接冲突，需裁定后复验：

| 编号 | 问题 | 与哪条判据冲突 | 严重度 |
| --- | --- | --- | --- |
| ISSUE-1 | 只写旧键 `[subagent].presets` 时**没有任何迁移提示**（CLI stderr 只有「工作区 …」一行） | 任务书「旧 `[subagent].presets` 给出迁移提示而非静默生效」；change spec 只要求「不静默丢弃」——**两者不是同一件事**，需人裁 | 中（判据冲突） |
| ISSUE-2 | **每次首派生恒记一行 `applied`**，且 `old_revision == new_revision`（配置没改也算一次重载） | spec「合法改一条 preset … 进程日志只有一行 `applied`」的字面读法（同一进程一次改动会看到两行） | 低（可观测噪声） |
| ISSUE-3 | 坏工具名的 rejected 行 `code=UNKNOWN_TOOL_NAME`、`detail="preset implementer 里有未注册的工具名：…"`，**不含 `[team.presets.*]` 键路径** | spec「一行 `rejected`（含 `CONFIG_*` 与键路径）」——未知键那一类满足，坏工具名这一类不满足 | 低 |

未验证项见第五节（U5 并发交错、U7 的 `protocol` / `GET /sessions` 运行时、D4 的 `model` 白名单）。

## 二、环境与方法

| 项 | 值 |
| --- | --- |
| 工作树 | 被测 `/tmp/uat-impl`（新分支 `uat/team-preset-hot-reload-impl`，指向 `b080fbc`）；基线 `/tmp/uat-base`（指向 `7df16aa`）。均为 `git worktree`，主工作区未切换 |
| Python / 依赖 | 3.13.5；`uv sync --frozen`（`uv run` 不带 `--frozen` 会因索引里 `aiohttp>=3.14.5` 不可解而失败，锁文件可解） |
| 场次驱动 | `/tmp/uat-run/driver.py`（副本 `evidence/uat-driver.py`）：`HostState` + `create_session` + **会话自己的工具面**（`lead.env.components.tool`，与 `model/request.tools` 同源）派发 `team_spawn`；子会话事实从 `session/start` 读 `preset` / `preset_persona` / `tools` / `components[subagent/presets].config_hash` |
| 进程日志 | harness 的 `team.presets.reload` 写 stderr；驱动重定向到 `*.err` 后按行计数 |
| 配置校验 | CLI 黑盒：`uv run --frozen minihns run --config … --provider mock --fixture …`，看退出码 / stderr / 是否建日志 |
| 真实端点 | `deepseek` / `deepseek-chat`，`--proxy $HTTPS_PROXY`（沙箱内 httpx 直连 120s 超时，而 curl 直连同一端点 200、经代理也通，故按产品口径用显式 `--proxy`）；由**真实模型自己发** `team_spawn` |
| 基线对照 | 同一份 `[team.presets.explorer]` 配置分别在 `7df16aa` 与 `b080fbc` 上跑 CLI |

## 三、场次与观察表

| # | 场次 | 判据 | 实测 | 判决 | 证据 |
| --- | --- | --- | --- | --- | --- |
| U1 | 合法重载只影响下一次派生 | 新成员含新工具；旧成员与 Lead 不变；改动的 stderr 恰好一行 `applied` | 成员 A `tools=["read"]`、`config_hash=671e5a19b650`；改表后成员 B `tools=["glob","read"]`、`config_hash=b6557ae685f1`；A 的两项复读逐字相同；Lead 工具面 24 件未变。stderr：首派生一行 no-op + 改动后一行真 `applied`（见 ISSUE-2） | PASS（功能）；ISSUE-2 | `evidence/u1.facts`、`evidence/u1.err` |
| U2 | 非法整表拒绝、只一行 | 旧表继续、好条目也不生效、同一坏内容只一行 `rejected` | 候选把 `explorer` 加 `glob`（合法）同时把 `implementer.tools` 写成 `no_such_tool`：随后 3 次派生全部 `OK` 且 `tools=["read"]`、hash 仍旧；stderr 恰好 1 行 `rejected`，`code=UNKNOWN_TOOL_NAME`。另测未知键候选：1 行 `rejected`、`code=CONFIG_UNKNOWN_KEY`、`detail="[team.presets].explorer 里有未知的键：model"`，旧表继续 | PASS（ISSUE-3 记 detail 缺路径） | `evidence/u2.facts`、`u2.err`、`u2b.facts`、`u2b.err` |
| U2b | `touch` 不改内容 | 零行重载日志 | `os.utime(+3s)` 后派生：`tools` 不变、stderr 无新行（仅首派生那行 no-op） | PASS | `evidence/u3.facts`、`u3.err` |
| U2c | 运行中删掉配置文件 | 旧表继续、一行 `rejected` | 派生仍 `OK`、`tools=["read"]`；1 行 `rejected`，`code=CONFIG_NOT_FOUND` | PASS | 同上 |
| U3 | 删除装配期已授权的 id | 整表拒绝、旧内容仍可用 | 候选只留 `implementer`：`explorer` 派生仍 `OK`/`["read"]`、`implementer` 仍 `["write"]`、hash 仍旧；1 行 `rejected`，`code=CONFIG_INVALID_VALUE`，`detail="重载候选删掉了装配期已授权的 preset：explorer"` | PASS | `evidence/u4.facts`、`u4.err` |
| U4 | 新增 id 当前 Lead 不可选、新 Lead 可选 | 当前 Lead `TOOL_ARGS_INVALID`；新 Lead 能派生 | 当前 Lead `team_spawn(preset="reviewer")` → `TOOL_ARGS_INVALID`「未知的 preset：reviewer」，其 24 件工具面逐字不变；同一份文件另开 Lead 后派生 `reviewer` → `OK`、`tools=["read"]`、hash `c060487e5c1a`、表 `presets=3` | PASS | `evidence/u5.facts`、`u5.err` |
| U5 | 并发派生跨一次交换 | 每个成员全旧或全新 | **未验证**：只验证了「一次交换后旧成员与 Lead 逐字不变、交换是单引用赋值」；没有构造两个派生在同一交换点两侧交错的确定性用例（单事件循环 + 同步 `snapshot()` 使该交错不可稳定复现） | 未判 | U1/U6 的 facts |
| U6 | 已派生成员完全不动（含 idle 唤醒） | 工具/persona/技能/模型全冻结；idle 新轮不回读 | 成员派生后连改两次表（tools 与 persona 同时改，两次都 `applied`）：成员 `tools=["read"]`、`persona="旧的探索者"`、hash `5ad3d7d60906` 全程不变；团队消息唤醒后第 2 轮 `model/request.tools==["read"]`，且成员日志 `session/start` 仍只有 1 条（唤醒未重新装配） | PASS | `evidence/u6.facts`、`u6.err` |
| U7 | 可观测与冻结面 | 前后 hash 不同；无新 durable 事件；`protocol=1`；`GET /sessions` 十键不变 | 前后 hash `671e5a19b650` → `b6557ae685f1`，不同；成员日志事件类型只有 8 种既有类型，无任何 `team.presets*` durable 事件；`grep team.presets tests/test_event_vocabulary.py` 为 0；本 change 未改 `cli/host.py`、`events/`、`loop/`（`git diff --stat` 为空），`PROTOCOL_VERSION = 1`、`view()` 十键同函数 —— **HTTP 运行时未验证**（见第五节） | PASS（hash/事件面）；protocol 未验证 | `evidence/u7.facts`、`u7.err` |
| U8 | 默认关零回归 | 无 Team 工具、无重载日志、既有路径不变 | 空配置与 `[team] enabled=false` 两种：Lead 工具面各 18 件、`team_*` 计数 0，stderr **0 行**，普通 `subagent` 派生 `OK`；`b080fbc` 不写 `[team.presets]` 时行为与 `7df16aa` 逐点相同 | PASS | `evidence/defaultoff.facts`、`defaultoff.err` |
| U9 | O1 重命名与旧键 | `[team.presets.<name>]` 生效；旧键给迁移提示 | （a）同一份 `[team.presets.explorer]`：`7df16aa` **拒绝**（exit 2，`INVALID_ARGUMENT: [team] 里有未知的键：presets`），`b080fbc` **接受**（真实端点成员按它派生）→ 重命名生效。（b）只写旧键：成员派生 `OK`、`tools=["read"]`、hash `3eba0f6ed2a8`，**stderr 无任何提示**（CLI 只有「工作区 …」）。（c）两表并存 + 新 Lead：成员走 team 表（`["glob","read"]`、persona `team 表的人格`），普通 `subagent` 仍走 `[subagent]` 表（`["read"]`、persona `subagent 表的人格`）→ 唯一来源语义成立 | (a)(c) PASS；(b) **与任务书判据不符** → ISSUE-1 | `evidence/base1.err`、`impl_oldkey.err`、`oldkey.facts`、`oldkey.err` |
| U10 | `model` 字段当前应被明确拒绝 | `CONFIG_UNKNOWN_KEY`、退出码 2、不建日志 | 启动期 CLI：exit **2**，`INVALID_ARGUMENT: [team.presets].explorer 里有未知的键：model`，`--session-dir` 目录不存在；装配层直接调用 `build_team_presets` 得 `ConfigFailure.code == "CONFIG_UNKNOWN_KEY"`；重载期同类候选 → 1 行 `rejected`、`code=CONFIG_UNKNOWN_KEY`、旧表继续 | PASS（注意：`CONFIG_*` 只在装配层可见，CLI 面只有 `INVALID_ARGUMENT`，与本仓库既有配置错误的呈现一致） | `evidence/c1.err`、`c3.err`、`u2b.err` |
| U11 | 真实端点一次成员派生 | preset 生效、条目形状不变 | Lead（host 装配）工具面含 6 件 Team 工具；真实模型发 `team_spawn{name:"scout",preset:"explorer"}` → `OK`；成员 `session/start`：`preset=explorer`、`persona="你是只读探索者：只查证，不改文件。"`、`tools=["glob","read"]`、hash `5ca8b3631c0e`、成员 `model/request.tools==["read","glob"]`、`model` 全程只有 `deepseek-chat`；成员实际只调 `read` 并 `MODEL_COMPLETED`。条目形状：`session/start` 键集与 mock 场次逐字一致（persona 存在时多 `preset_persona`；真实端点另多 `model`/`base_url`/`api_key_env` 三键，由 provider 决定，与本 change 无关）；preset 条目字段仍只有 `tools`/`persona`/`skills` | PASS | `evidence/real.facts`、`real.err` |

## 四、逐条原始输出（节选，逐字）

命令（每个场次同形，`<场景>` 取 u1…u7 / u2b / defaultoff / oldkey / real）：

```bash
cd /tmp/uat-impl && uv run --frozen python /tmp/uat-run/driver.py <场景> 2>/tmp/uat-run/<场景>.err
```

U1（合法重载：首派生 no-op 行 + 改动后一行）：

```json
{"event": "team.presets.reload", "outcome": "applied", "old_revision": "671e5a19b650", "new_revision": "671e5a19b650", "presets": 2, ...}
{"event": "team.presets.reload", "outcome": "applied", "old_revision": "671e5a19b650", "new_revision": "b6557ae685f1", "presets": 2, ...}
```

```text
first : preset=explorer tools=[read]      hash=671e5a19b650
second: preset=explorer tools=[glob,read] hash=b6557ae685f1
first_reread == first : true
```

U2 补充（未知键候选：`CONFIG_UNKNOWN_KEY` + 键路径 + 旧表继续）：

```json
{"event": "team.presets.reload", "outcome": "rejected", "code": "CONFIG_UNKNOWN_KEY", "detail": "[team.presets].explorer 里有未知的键：model", "active_revision": "671e5a19b650", ...}
```

U3（删掉已授权 id）：

```json
{"event": "team.presets.reload", "outcome": "rejected", "code": "CONFIG_INVALID_VALUE", "detail": "重载候选删掉了装配期已授权的 preset：explorer", ...}
```

U6（连改两次表 + idle 唤醒后仍冻结）：

```text
before : tools=[read] persona=旧的探索者 hash=5ad3d7d60906
after  : tools=[read] persona=旧的探索者 hash=5ad3d7d60906   member_unchanged=true
request_tools : [["read"], ["read"]]   session/start 计数=1
```

U9-b（只写旧键，CLI 面 stderr 全文）：

```bash
cd /tmp/uat-impl && uv run --frozen minihns run --config /tmp/uat-run/cli/ws/oldkey.toml \
  --workspace /tmp/uat-run/cli/ws --session-dir /tmp/uat-run/cli/impl-oldkey \
  --provider mock --fixture /tmp/uat-run/cli/turns.json -p "hi" --yes
```

```text
EXIT=0
工作区 /tmp/uat-run/cli/ws          # ← stderr 全文；没有任何迁移提示
```

U9-a（基线 vs 实现，同一份 `[team.presets.explorer]`）：

```text
7df16aa: EXIT=2  INVALID_ARGUMENT: [team] 里有未知的键：presets
b080fbc: 接受（真实端点成员按该表派生，tools=[glob,read]）
```

U10（`model` 键）：

```text
EXIT=2
INVALID_ARGUMENT: [team.presets].explorer 里有未知的键：model
session 目录：不存在
装配层：ConfigFailure(code='CONFIG_UNKNOWN_KEY')
```

U11（真实端点，`deepseek-chat`，模型自己发派生）：

```text
lead tool/call : team_spawn {"name":"scout","task":"用 read …","preset":"explorer"}
lead result    : OK 成员已创建：fa95ac79d08e42f0b1022a8857fc2959
member start   : entry=subagent depth=1 preset=explorer
                 persona="你是只读探索者：只查证，不改文件。" tools=[glob,read] hash=5ca8b3631c0e
member calls   : read {"file_path":"README.md","limit":5} → OK
member ends    : MODEL_COMPLETED
```

提交与产物 sha：

```text
b080fbc4e2efaf7b75cad826cc5e348f183989ee  feat(team): 成员 preset 表热重载——派生门懒检查、整表交换、失败保持旧表
c81ff28d4baf67ff8b6d390f4cf3265c0940bf3e  feat(team): O1 修正——成员 preset 的配置源改为 [team.presets.*]
7df16aa3af6a44b6445040aef1b7b59545e55761  merge: docs/c10-closeout … (基线)
team-preset-hot-reload-impl.patch  sha256 1dacfd4542992d6414174c66b0ffaf351dce47f44dc87c9a9f28d34fdb730cab（2368 行）
```

补充（非验收证据）：实现自带用例 `uv run --frozen pytest tests/test_team_preset_hot_reload.py tests/test_team_presets.py -q` → `23 passed in 1.74s`。

## 五、未验证项（不许当通过）

1. **U5 并发派生跨交换**：没有两个派生同时落在交换点两侧的确定性用例；实现侧也以「单事件循环 + 同步 `snapshot()`」为前提。要补需要注入可控的 `snapshot()` 时序。
2. **U7 的 `protocol=1` 与 `GET /sessions` 十键的运行时观测**：本沙箱里 `minihns serve --http` 起得来、打印「serve 监听 …」，但前台 shell 连不上该端口（`curl -i /health` 连接被拒；进程仍在），无法做 HTTP 面观测。静态事实：本 change 未改 `cli/host.py`，`PROTOCOL_VERSION = 1`，`view()` 仍是十键同一函数。
3. **D4 / `M0` 模型白名单**：基线无 `model` 字段，本 change 只冻结 tools/persona/skills；「白名单外 model 整表拒绝」随 `team-model-tiering` 落地后补验。
4. **写一半的 TOML（读到的字节恰好可解析但语义半套）**：只测了「文件缺失」与「坏工具名/未知键」，没做写半截的竞态注入。
5. 一次真实端点运行里的 `RuntimeWarning: coroutine 'connect_tcp.<locals>.try_connect' was never awaited`：出现在驱动收尾（取消仍在连接中的成员）之后，未判定是否产品问题，留给实现侧确认。

## 六、复现

```bash
# 0) 工作树（主工作区不动）
git fetch origin change/team-preset-hot-reload-impl exp/agent-team-0.1.5
git worktree add -b uat/impl /tmp/uat-impl b080fbc4e2efaf7b75cad826cc5e348f183989ee
git worktree add -b uat/base /tmp/uat-base 7df16aa3af6a44b6445040aef1b7b59545e55761
cd /tmp/uat-impl && uv sync --frozen

# 1) 语义场次（stderr 重定向后计数；facts 打一行 JSON）
for s in u1 u2 u2b u3 u4 u5 u6 u7 defaultoff oldkey; do
  uv run --frozen python /tmp/uat-run/driver.py "$s" 2>"/tmp/uat-run/$s.err"
done

# 2) 真实端点（模型自己发 team_spawn；本沙箱必须显式走代理）
uv run --frozen python /tmp/uat-run/driver.py real 2>/tmp/uat-run/real.err

# 3) 配置面黑盒
uv run --frozen minihns run --config <cfg> --workspace <ws> --session-dir <sd> \
  --provider mock --fixture <turns.json> -p "hi" --yes; echo "EXIT=$?"
```

## 七、问题与建议（ISSUE 单据）

- **ISSUE-1（判据冲突，需人裁）**：任务书要求旧键「给出迁移提示」，而 change 的 design §6.4 把「旧键不静默」定义为「仍按 `[subagent].presets` 映射、与 C-10 逐点相同」，实现与 design 一致、与任务书不一致。两种处置都行，但不能都不做：
  (a) 在 `[team] enabled=true` 且无 `[team.presets.*]` 但存在 `[subagent].presets` 时打一行 stderr 迁移提示——代价是破坏「默认关零回归」的字面判据（会多一行），需要同步改 U8；
  (b) 把验收口径改成「旧键仍生效、且不覆盖 `[team.presets.*]`」——本 UAT 的 U9(a)(c) 已覆盖。
- **ISSUE-2（可观测噪声）**：`TeamPresetCatalog.snapshot()` 在 `_digest is None` 的首派生上直接走「候选→发布→`applied`」，即使 revision 没变。建议首派生只在 revision 变化时记 `applied`（或改用 `baseline` 事件名），否则「一次改动一行」在整进程读数上不成立。
- **ISSUE-3（错误细节）**：`_preset_entries` 里坏工具名的分支仍用旧文案 `preset {id} 里有未注册的工具名`，没有 `section` 前缀；未知键分支已带 `[team.presets].explorer`。按 spec 的「含 `CONFIG_*` 与键路径」应统一（顺带注意现有键路径渲染成 `[team.presets].explorer`，不是 `[team.presets.explorer]`）。
- 另记（不判 FAIL）：运行中的 Lead 在装配时没有 `[team.presets.*]`、之后文件里新增了这张表时，**不激活且不记任何日志**（design §6.4 明确「不激活」，要新 Lead 会话）。运维上「我加了表怎么没反应」是可能出现的疑问，建议在 spec 的可观测面里写清。

## 八、产物

- 本文件（工作区）：`docs/verification/team-preset-hot-reload-uat.md`
- 共享盘：`/trae/shared/agv2_f0ca96fb17e8e9211f600817ed9261cdb3a0e84a/team-preset-hot-reload-uat/`
  - `team-preset-hot-reload-impl.patch`（`7df16aa..b080fbc`，2368 行）、`commits.txt`、`SHA256SUMS`
  - `evidence/`：`uat-driver.py` + 各场次 `*.facts` / `*.err` + CLI 证据（`c1.err`、`c3.err`、`base1.err`、`impl_oldkey.*`）+ `serve-attempt.err`
- **未推送**：`change/team-preset-hot-reload-impl`、`exp/agent-team-0.1.5` 的远端引用未动；两个 UAT 本地分支仅存在于本沙箱。
