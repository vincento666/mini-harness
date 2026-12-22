# 独立验收报告 · 模型分层（tiering）v2

- **被测**：`change/team-model-tiering-v2` @ `8ad1690f53a1e8ce9e3aa6b3e95f1293e94c3abe`
  （`d01bf6d` design → `25a49fa` spec → `5658f87` code → `8ad1690` 派生测试）
- **基线**：`change/team-preset-hot-reload-docs-v3` @ `9fc16b5f7dfb69394df9488c9a36b0bdc98a15e9`（确认为 8ad1690 的祖先）
- **验收人**：测试工程师（独立会话、只读副本、不改代码、不推送、不合并）
- **验收时间**：2026-12-22
- **三态结论**：**ISSUES**

> **一句话**：配置面、装配期闸门、白名单、迁移提示、规模、热重载 hash 全部符合；但**成员模型绑定在线上没有生效**——成员实际仍用父会话的模型，而 `session/start.model` / `model/request.model` 记的是"想让它用的模型"。日志与实际调用不一致，点 1 判不通过，点 6 的点 7 的一部分连带受影响。

---

## 一、判定表

| # | 验收点 | 判定 | 依据类型 |
|---|---|---|---|
| 1 | 只换 `endpoint.model`，另三条端点事实与父一致 | **FAIL** | measured（拦截器 + 线上请求体） |
| 2 | preset 表即白名单，无第二入口/派发期兜底 | **PASS** | measured（5 个入口逐一实测 + 线上工具 schema） |
| 3 | mock 下写 `model` 装配期拒绝 | **PASS** | measured（退出码 + stderr 原文 + 日志目录） |
| 4 | `model` 坏值（空串/空白/非字符串）→ `CONFIG_INVALID_VALUE` | **PASS**（附注） | measured |
| 5 | 迁移提示指向 `[team.presets.<name>]`，不与成员表并存 | **PASS** | measured |
| 6 | `facts()` 带 `model`；只改模型也换 `revision`/`config_hash`；新派生用新模型、已派生不变 | **部分 PASS / 部分 FAIL** | measured |
| 7 | 真实端点派生一次，模型名证据 + 首 chunk TTFT | **部分 PASS**（关键项未验证） | measured + inferred |
| 8 | 每段 ≤400 行、≤20 文件，合计与分段一致 | **PASS** | measured |

---

## 二、方法与环境

- 只读副本：`git worktree add --detach /tmp/uat-mt2 8ad1690`，未修改仓库任何文件，未提交、未推送。
- 运行时：Python 3.13.5、`.venv` 由 `uv sync --frozen` 建立。
- 三种取证手段：
  1. **拦截器**（`scripts/fake_llm.py`）：本地 OpenAI 兼容假端点，逐条落盘 `URL / Host / Authorization 哈希 / 请求体 model / tools schema 键名 / 首个 user 消息`，并把"实际服务该请求的 model"写回响应正文（`SERVED-BY:<model>`）。
  2. **真 CLI / 真 host**：`minihns run`、`minihns host --http`（端口 7831/7832/7834），真子进程、真日志目录。
  3. **真端点**：`https://api.deepseek.com`，显式 `--proxy http://127.0.0.1:18080`（harness 忽略环境代理，故必须走 flag）。
- 判定口径：`measured` = 本条判据有当场命令行输出/日志/线上抓包支撑；`inferred` = 只由代码阅读或旁证推断，未直接观测。

---

## 三、逐点证据

### 点 1 · 只换 `endpoint.model` —— **FAIL（measured）**

配置（`CONFIG_V1`，见 `scripts/drive_intercept.py`；改表后的 `CONFIG_V2` 只动 `model` 一行，原文留在 `raw/intercept/result.json` 的 `config_v2`）：

```toml
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"

[team.presets.reviewer]
tools = ["read"]
```

父会话启动参数：`--provider deepseek --base-url http://127.0.0.1:8791/v1 --model deepseek-reasoner`。

**成员日志说它用 `deepseek-chat`**：

```
member 444d8933 preset= explorer start_model= deepseek-chat | model/request= ['deepseek-chat', 'deepseek-chat']
member bc0d6881 preset= reviewer start_model= deepseek-reasoner | model/request= ['deepseek-reasoner']
```

**线上抓包说它用的是父的 `deepseek-reasoner`**（`raw/intercept/fake-llm.jsonl`，全部 10 条请求无一例外）：

```
seq 1 parent          model=deepseek-reasoner  stream=True  first_user='PARENT-MARK 建两个成员'
seq 2 child-explorer  model=deepseek-reasoner  stream=None  first_user='CHILD-EXPLORER 读一句话并复述'
seq 3 child-reviewer  model=deepseek-reasoner  stream=None  first_user='CHILD-REVIEWER 读一句话并复述'
seq 7 child-explorer  model=deepseek-reasoner  stream=None  first_user='CHILD-EXPLORER 读一句话并复述'
seq 9 child-explorer  model=deepseek-reasoner  stream=None  first_user='CHILD-EXPLORER 第二轮派生'
```

请求体原文（`raw/intercept/wire/req-02.json`，成员第一个请求）：

```json
{ "kind": "child-explorer",
  "body": { "model": "deepseek-reasoner", "stream": null,
            "messages": [ {"role":"system", "...": "..."},
                          {"role":"user", "content":"CHILD-EXPLORER 读一句话并复述"} ],
            "tools": [ … 只有 read 一个工具 … ] } }
```

再加一层无歧义证据——把"实际服务这个请求的 model"写回正文，成员日志里收到的正是父的模型：

```
member 444d8933 model/response.content= ['SERVED-BY:deepseek-reasoner', 'SERVED-BY:deepseek-reasoner']
member 8bbb1295 start_model= deepseek-chat-v2 → model/response.content= ['SERVED-BY:deepseek-reasoner']
```

**另三条端点事实确实与父一致（这一半成立，measured）**：三者都打同一个 `http://127.0.0.1:8791/v1/chat/completions`，`Authorization` 的 SHA256 全部相同（`5e5203f8e629d7cc…`，来自同一个 `DEEPSEEK_API_KEY`），`session/start` 里 `provider=deepseek`、`base_url` 与 `api_key_env` 与父逐字相同。

**根因（inferred，但由上面 measured 的线上行为反推，方向唯一）**：

- 成员派生只改了设置里的端点，没有换 provider 实例：
  - `src/mini_harness/tools/subagent.py:227-230` 只做 `endpoint = replace(parent.endpoint, model=model)`；
  - `src/mini_harness/tools/subagent.py:361` 建子会话时 `provider=parent.provider`——provider 是父的那一个实例。
- `OpenAICompatProvider` 的模型在构造时固定（`src/mini_harness/provider/openai_compat.py:452` `self._model = model`），装配期由 `src/mini_harness/session/assembly.py:491` 的 `build_provider(...)` 用父的 model 建好后，子会话拿不到新的。同一仓库里"换模型要重建 provider"的正确范式在 `src/mini_harness/session/host.py:1580`（`env = replace(env, provider=pending.provider, settings=settings)`），派生路径没有照做。
- `provider=parent.provider` 本身是基线 `9fc16b5` 就有的（`git show 9fc16b5:src/mini_harness/tools/subagent.py` 第 344 行同样一行），所以**缺陷属于本 change**：它引入了"改 endpoint 就换模型"的语义，但没把这条语义接到 provider 实例上。

**影响**：
1. 功能上模型分层完全不生效——成员跑的还是父模型（成本、能力、限流都不变）。
2. 更严重的是**日志失真**：`session/start.model` 与 `model/request.model` 记 `deepseek-chat`，实际调用 `deepseek-reasoner`。规格明写"每次调用的模型真相仍是 `model/request.model`"，不变量 A（日志唯一真源）也被这条记录破坏。
3. 点 6 的"新派生用新 model"、点 7 的"成员真用了配置里的 model"随之不成立。

**为什么现有测试没抓住（也解释了 `8ad1690` 为什么全绿）**：`tests/test_team_model_tiering.py` 全程用 `FixtureProvider`，它根本没有端点，判据只读 `model/request` 这类日志字段（日志来自 `settings.endpoint`），所以"日志写什么就过什么"。要抓住它，判据必须落到 HTTP 层（一个本地 OpenAI 兼容桩 + 断言请求体 `model`），而本 change 的 `209` 行实现里没有任何一处把模型写进 provider。

### 点 2 · preset 表即白名单 —— **PASS（measured）**

| 入口 | 结果 | 原文 |
|---|---|---|
| `[team] allowed_models = [...]` | exit 2 | `INVALID_ARGUMENT: [team] 里有未知的键：allowed_models` |
| `[team.presets.x] tier = "fast"` | exit 2 | `INVALID_ARGUMENT: [team.presets].explorer 里有未知的键：tier` |
| `[team] max_members = 2` | exit 2 | `INVALID_ARGUMENT: [team] 里有未知的键：max_members` |
| `[subagent.presets.x] model` | exit 2 | `INVALID_ARGUMENT: [subagent.presets].explorer 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent` |
| 线上工具 schema（父会话 24 个工具，含 `team_spawn`/`send_message`/`subagent`） | 无模型键 | `tool_schema_model_keys=[]`（对 `model`/`tier`/`auto` 递归扫描，`raw/intercept/wire-tools-parent.json`） |
| 派发期未知 preset（`team_spawn(preset="ghost")`） | 不建子日志 | `tool/result.outcome=TOOL_ARGS_INVALID`、`content=未知的 preset：ghost`、`child_sessions=0` |

结论：**没有第二处白名单、没有派发期兜底、没有 fallback**；模型只有"表里写了"与"不写就继承"两条来源。

附注（不判失败，但建议写进规格）：白名单只约束"绑定"，不约束"继承"——不写 `model` 的 `reviewer` 实测继承父 `deepseek-reasoner`（measured）。若父用 `--model` 或 host 的 `/sessions/{id}/model` 换到任意模型，成员也会跟着用表外模型。这与 spec 的两来源口径一致，但"preset 表即白名单"这句话的外延容易被读大，建议措辞收口。

### 点 3 · mock 下写 `model` 直接拒绝 —— **PASS（measured）**

```
############ A-mock-model ############
exit_code=2
--- stderr ---
INVALID_ARGUMENT: [team.presets] 不能在 provider=mock 下绑定模型：explorer 的 model 没有可生效的端点
--- stdout ---
--- sessions/ ---
```
（`sessions/` 为空 = 装配期失败，不是派发期；无 `工作区 …` 那行，说明连日志目录都没建。）

对照组（同一份配置去掉 `model`）：`exit_code=0`，`sessions/` 里有一条 `*.jsonl` ——证明被拒的是"mock + model"这一组合，不是 mock 本身。

附注（口径，不判失败）：配置层码 `CONFIG_INVALID_VALUE` **不出现在 stderr**，CLI 面统一是 `INVALID_ARGUMENT`（装配层把配置码映射成 `INVALID_ARGUMENT`，见 `src/mini_harness/session/assembly.py`）。规格已写"CLI 面上是 `INVALID_ARGUMENT`"，所以这是两层分工、不是缺陷；但若要"错误码原文 = `CONFIG_INVALID_VALUE`"，当前 CLI 表面拿不到。

### 点 4 · `model` 的坏值 —— **PASS（measured）**

三例全部走 `--provider deepseek`（不是 mock），证明坏值判定先于 mock 判定：

```
B-empty:     model = ""     → exit 2  INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串
C-blank:     model = "   "  → exit 2  INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串
D-nonstring: model = 3      → exit 2  INVALID_ARGUMENT: [team.presets].explorer.model 必须是非空字符串
```

三例 `sessions/` 均为空（不建日志），`detail` 都点名 `explorer`。

### 点 5 · 迁移提示 —— **PASS（measured）**

```
G-subagent-model: [subagent.presets.explorer] model = "deepseek-chat"
→ exit 2  INVALID_ARGUMENT: [subagent.presets].explorer 不接受 model：成员模型写在 [team.presets.explorer].model，[subagent.presets] 只服务普通 subagent

H-both: 同时写 [team.presets.explorer].model 与 [subagent.presets.explorer].model
→ exit 2  同一条迁移提示（不因为成员表也写了就放行）
```

"不与成员表并存"成立：旧键位置永远被拒，不会被成员表"覆盖"成合法配置；`sessions/` 为空。

### 点 6 · `config_hash` 敏感性与热重载 —— **部分 PASS / 部分 FAIL（measured）**

- **只改一个模型名就换 revision（PASS）**：配置文件只动 `model` 一行（`deepseek-chat` → `deepseek-chat-v2`），宿主 stderr 原文：

```json
{"event": "team.presets.reload", "outcome": "applied", "old_revision": "f1898c4bb1ce",
 "new_revision": "f996cad8e2f0", "presets": 2, "candidate_hash": "ea85cf97…"}
```

- **成员 `session/start.components` 里的 `subagent/presets.config_hash` 同步变（PASS）**：旧派生 `f1898c4bb1ce` → 新派生 `f996cad8e2f0`；其余组件（provider/context/compaction/memory/skill/runner）hash 逐字不变，工具表 `["read"]`、`max_steps`、`sandbox` 也都不变——模型与权限/工具确实是两条独立轴。
- **已派生成员（含 idle 唤醒）不变（PASS，模型维度 measured）**：`scout` 被 `send_message` 唤醒、跑完第二轮后 `model/request` 仍是 `deepseek-chat`（`turn2.scout_model_requests = ["deepseek-chat","deepseek-chat"]`），`session/start` 未被重写。
- **新派生用新 model（日志层 PASS / 线上层 FAIL）**：新成员 `start_model=deepseek-chat-v2`、`model/request=deepseek-chat-v2`，但线上请求体是 `deepseek-reasoner`，正文回显 `SERVED-BY:deepseek-reasoner` —— 同缺陷 D-1。

### 点 7 · 真实端点一次 —— **部分 PASS（关键项未验证）**

两次真实派生，两个方向交叉验证（`https://api.deepseek.com`，显式 `--proxy`）：

| 运行 | 父 `--model` | `[team.presets.explorer].model` | 成员日志 `model/request` | 成员往返 | 父首 chunk TTFT | 成员 `assistant/chunk` |
|---|---|---|---|---|---|---|
| 正 | `deepseek-reasoner` | `deepseek-chat` | `deepseek-chat` | 410 ms | **331.2 ms** | 0 条 |
| 反 | `deepseek-chat` | `deepseek-reasoner` | `deepseek-reasoner` | 480 ms | **325.0 ms** | 0 条 |

- 真实端点派生成功、成员确实发起了自己的模型调用（成员 `usage.input_tokens=923/155`、`output_tokens=2`、`stop_reason=MODEL_COMPLETED`，均为端点回的真值）。
- **成员没有 `assistant/chunk`**：子会话不装流式 sink（`SessionEnv(provider=…)` 未传 `stream`），`model/response.first_token_ms=null`、`chunks=0`。所以"首个 `assistant/chunk` 的 TTFT"在成员上**不可得**；能给的替代指标是 `model/request → model/response` 墙钟 410/480 ms，以及父的首 chunk TTFT 331.2/325.0 ms（该值由 harness 自算的 `first_token_ms` 与按 `ts` 复算的 331.5 ms 互相印证）。
- **真实端点上成员"实际"用了哪个模型：未验证**。响应里的 `model` 字段不落日志；且该端点对两个模型名都回 `reasoning_content`（父配 `deepseek-chat` 也拿到 reasoning 块），所以"有没有推理块"不能当判别器。线上实际模型只有在拦截器那一轮可判——而那一轮的结论是 D-1。

### 点 8 · 规模 —— **PASS（measured）**

```
d01bf6d  insertions=179 deletions=91  total=270  files=3
25a49fa  insertions=215 deletions=90  total=305  files=4
5658f87  insertions=188 deletions=21  total=209  files=5
8ad1690  insertions=261 deletions=0   total=261  files=1
---------------------------------------------
基线..被测  insertions=843 deletions=202 total=1045 files=13
```

- 用户给的 270 / 305 / 209 / 261 与实测逐段一致；合计 1045 行 / 13 文件与 `git diff --stat 9fc16b5..8ad1690` 完全一致。
- 每段均 ≤400 改动行、≤20 文件；13 个文件**没有任何一个跨段重复出现**（每文件只属于一段）。
- 流程提示（不计入本 change 判据）：合计 1045 行 > 团队规范 §13 的单 PR ≤400 行硬约束。若四段合成一个 PR 会超限，需按段拆 PR；合并前请确认 PR 拆分口径。

---

## 四、缺陷单

### D-1（阻断）成员 preset 的 `model` 未作用到 provider，成员实际使用父模型；日志记录了未生效的模型

| 项 | 内容 |
|---|---|
| 严重度 | 阻断（本 change 的核心能力不生效 + 日志失真） |
| 复现 | 见「五、复现步骤」第 1 步 |
| 期望 | 成员线上请求体 `model` = `[team.presets.explorer].model`；`provider`/`base_url`/`api_key_env` 与父一致 |
| 实际 | 成员线上请求体 `model` = 父 `--model`；`session/start.model` / `model/request.model` 仍写 preset 的模型 |
| 证据 | `raw/intercept/fake-llm.jsonl`（seq 2/3/7/9）、`raw/intercept/wire/req-02.json`、`raw/intercept/sessions/*.jsonl` 的 `SERVED-BY:` 正文 |
| 定位 | `src/mini_harness/tools/subagent.py:227-230` 只改 `settings.endpoint`；`src/mini_harness/tools/subagent.py:361` `provider=parent.provider`；`OpenAICompatProvider` 的 `_model` 构造期固定（`src/mini_harness/provider/openai_compat.py:452`） |
| 修复方向（不建议由我改） | 派生时按 `child_settings.endpoint` **重建 provider**（照 `src/mini_harness/session/host.py:1580` 的既有范式），或让 provider 在每次 `generate` 前读 `env.settings.endpoint.model`；两者都要一并考虑 `base_url`/`api_key_env` 的取用一致性 |
| 判据补强 | 现有 `tests/test_team_model_tiering.py` 用 `FixtureProvider`（无端点），只能证明日志；需补一条 seam ⑤/⑦ 的 HTTP 桩判据：**断言子会话请求体里的 `model`**，并断言 `base_url`/`Authorization` 与父相同 |
| 回归面 | 修好后需重跑点 1/点 6（新派生）/点 7，并确认 `subagent`（非 Team）路径未被打断 |

---

## 五、复现步骤（全部在只读副本内完成）

```bash
# 0. 只读副本
git worktree add --detach /tmp/uat-mt2 8ad1690 && cd /tmp/uat-mt2
uv sync --frozen

# 1. 点 1/点 6 的线上取证：本地假端点 + 真 host，三轮（派生 → 改表 → 唤醒 + 再派生）
env -u COVERAGE_PROCESS_START python3 scripts/drive_intercept.py    # 产物：run-intercept/
python3 - <<'PY'   # 关键断言：成员请求体的 model
import json,pathlib
for line in pathlib.Path('run-intercept/fake-llm.jsonl').read_text().splitlines():
    r=json.loads(line); print(r['seq'], r['kind'], r['model'])
PY

# 2. 点 2（未知 preset 派发期闸门）
python3 scripts/drive_unknown_preset.py

# 3. 点 3/4/5/2（装配期闸门 10 例）
bash scripts/cases_assembly.sh

# 4. 点 7（真实端点，显式 --proxy）
UAT_PARENT_MODEL=deepseek-reasoner UAT_BOUND_MODEL=deepseek-chat python3 scripts/drive_real.py
```

> 说明：`scripts/*.py` 里 `REPO = /tmp/uat-mt2` 是只读副本路径；`fake_llm.py` 默认监听 127.0.0.1:8791，`drive_*.py` 里端口可覆盖。本地假密钥已被脱敏为 `<local-fake-key>`。

---

## 六、未验证清单（显式列出，不计入 PASS）

| 项 | 原因 | 备注 |
|---|---|---|
| 成员"实际"使用的模型（真实端点） | 端点响应 `model` 不落日志；该端点对两个模型名都回 reasoning，无法旁证 | 线上模型只在拦截器那轮可判，结论为 D-1 |
| 成员首个 `assistant/chunk` 的 TTFT | 成员不装流式 sink，日志里没有 `assistant/chunk`、`first_token_ms=null` | 替代指标：成员往返 410/480 ms；父 TTFT 331.2/325.0 ms |
| 已派生成员"既有日志记录未被改写" | 我的运行没有在改表前做日志前缀快照 | `inferred`：`EventLog` 只追加；模型维度已 measured 为不变 |
| UAT 骨架的 U5（熔断不换模型）、U7（零回归整轮） | 不在本次 8 条判据内，未逐场次跑 | `tests/` 内有对应用例且全绿，但不等于独立验收 |
| 变异测试一轮 | 不在本次委托范围 | — |
| `git push` / PR 面上的门禁（三端 CI） | 本次只读、不推送 | 本机四道门禁已实测全绿 |

---

## 七、旁证：四道门禁实测（供参考，不替代独立验收）

只读副本内实测，退出码全 0：

```
ruff format --diff src tests   174 files already formatted            exit=0
ruff check src tests           All checks passed!                     exit=0
mypy --strict src              Success: no issues found in 62 files   exit=0
coverage report --fail-under=94  TOTAL 9460 533 94.37%                exit=0
pytest -q                      1695 passed, 29 skipped in 758.96s
```

`src/mini_harness/tools/subagent.py` 覆盖率 98.47%，**仍未能覆盖 D-1**——因为该缺陷不在 Python 分支上，而在"日志字段与 provider 实例不一致"这一跨对象事实上。

---

## 八、产物清单

```
raw/size-gate.txt                  点 8 的 numstat/stat 原始输出
raw/assembly-cases.txt             点 2/3/4/5 的 10 个用例（stdout/stderr/exit/sessions）
raw/intercept/result.json          点 1/6 的结构化结果（模型、端点、components hash）
raw/intercept/fake-llm.jsonl       线上请求逐条记录（URL/鉴权哈希/model/tools 键）
raw/intercept/wire/req-01..10.json 10 个请求体的完整原文
raw/intercept/sessions/*.jsonl     父与三个成员的真实会话日志（含 SERVED-BY 回显）
raw/intercept/host.stderr.log      热重载事件（old/new revision）原文
raw/unknown-preset/                未知 preset 派发期闸门（TOOL_ARGS_INVALID，0 子日志）
raw/real-endpoint/                 真实端点：父 reasoner / 成员 chat
raw/real-endpoint-reverse/         真实端点：父 chat / 成员 reasoner
raw/gates.txt                      四道门禁原文
scripts/                           可复跑的四个驱动 + 假端点 + 用例脚本
```
