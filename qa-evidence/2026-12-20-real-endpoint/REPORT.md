# exp 线真实端点验收报告（1.1 / 1.2 / 1.3）

**日期**：2026-12-20（Asia/Shanghai）。**执行者**：测试工程师（独立上下文，非实现者）。**判定口径**：真跑远端模型，只认命令退出码、HTTP 状态、落盘日志；mock 结果不进入本报告。**未改产品代码、未合并、未推送**。

## 结论先行

| 目标 | 场次 | 判决 | 一句话 |
| --- | --- | --- | --- |
| 1.1 `change/subagent-live-registration-archive@4989a5d` | R1 | **PASS** | 文档入口脚本退出码 0，`source=remote`、448 个模型、宿主回出 `可用` |
| 1.1 | R2 | **PASS** | 运行中子会话 `status=running`、`depth=1`、`parent_session_id` 正确；`turns` 恒 0（1.1 规格如此） |
| 1.1 | R3 | **PASS** | 收尾后同 id 收敛为 `ended` 且只一条；父流 116 帧里 0 帧带子会话 `session_id` |
| 1.2 `change/subagent-live-visibility@c44714a` | 真实半（V1–V5） | **PASS** | 运行中可见 + 子直播 200（只 durable）+ 收尾 `stream/end` 后 `/events` 404、`/history` 200 + `turns` 与日志 29/29 一致 |
| 1.3 `change/subagent-structured-receipt@f67e199` | R1 | **PASS** | 回执恰八键、`child_session_id` 等于子日志 id、`turns/steps` 1/2 与日志相等、三段文本 |
| 1.3 | R2 | **ISSUES** | 文档写的「子会话读不存在文件后收尾」实测是**成功回执**（`MODEL_COMPLETED`），该场次触达不到失败分支 |
| 1.3 | R3 | **PASS** | 不派子代理时父日志没有 `subagent` 键，1 轮 1 步 |
| 1.3 补测（我加的三场） | R2b / R2c / R2d | **PASS** | 派发前失败、`MAX_STEPS`、围栏拒绝（`APPROVAL_UNAVAILABLE`）三条真实回执形状与计数全对 |

**给前置证据的净结论**：

- **1.1 归档**：R1–R3 三场真实端点全 PASS，之前「BLOCKED（缺 key）」的缺口已消除，归档的真实端点半成立。
- **1.2 合入 exp**：任务点名的四项（运行中可见、收尾 404、`turns/steps` 与日志一致、父流不混子帧）全 PASS，**服务端真实半成立**。壳侧观感场次（U1 画布 / U5 侧栏嵌套）本轮未跑，见「未覆盖」。
- **1.3 回执**：成功路径与三种非成功路径都有真实证据，但**文档 R2 的场次要改**（它的前提不成立）；`provider` 报错那条失败路径的真实证据仍缺（需故障注入）。因此 1.3 的 `tasks.md` 4.1 只能部分勾选。

## 0. 环境与口径

| 项 | 实测 |
| --- | --- |
| 仓库 / 主分支 | `https://github.com/vincento666/mini-harness`，工作区 `main=dd45448` 未被改动；三条线各建一个 **detached worktree**：`/tmp/qa/reg`(4989a5d)、`/tmp/qa/vis`(c44714a)、`/tmp/qa/rec`(f67e199)，`uv sync --frozen` 后运行 |
| 密钥 | `OPENROUTER_API_KEY` 只经环境变量传入；长度 73、前缀 `sk-or-`；**全文未打印、未落盘**（证据里除本报告描述的这个前缀外，没有 `sk-or-` 实值） |
| 端点 / 模型 | `https://openrouter.ai/api/v1`，`qwen/qwen4-35b-a3b`（`/models` HTTP 200，448 个模型，目标模型在列表内） |
| 网络 | 本沙箱设了 `HTTP(S)_PROXY`；harness 按 ADR 忽略环境代理，**直连必然超时**（见 §0.1），所以每次运行都显式传 `--proxy "$HTTPS_PROXY"` |
| 运行时 | Linux x86_64 / CPython 3.13 / uv 0.12.5；`minihns` 直接调各 worktree 的 `.venv/bin/minihns` |

### 0.1 直连失败的原文（说明为什么必须 `--proxy`）

curl 走环境代理能拿到 `/models` 200，但 harness 直连时：

```text
$ .venv/bin/minihns run --provider openrouter -p "ok" --max-steps 1 --yes --workspace … --session-dir …
PROVIDER_TIMEOUT: 无法联网：https://openrouter.ai/api/v1 超时
```

退出码 `1`，证据见 `env-probe/`。加 `--proxy "$HTTPS_PROXY"` 后同一命令退出码 `0`、`model/response` 正文 `ok`（`vis/smoke/sessions/b9d1eea….jsonl`）。

## 1. 1.1 `subagent-live-registration-archive`（4989a5d）

### R1 · 远端模型列表 + 父会话派发并完成

文档入口是脚本（mode 100644，用 `python` 调）：

```bash
MINIHNS_HOST_TOKEN=<40 字符> .venv/bin/minihns host --port 19530 \
    --session-dir …/script/sessions --workspace …/script/ws \
    --allow-auto-approval --provider openrouter --proxy "$HTTPS_PROXY"
python3 scripts/real-endpoint-verify.py --host-url http://127.0.0.1:19530 \
    --provider openrouter --base-url https://openrouter.ai/api/v1 \
    --token-env OPENROUTER_API_KEY --model qwen/qwen4-35b-a3b \
    --evidence-out …/script/script-evidence.json
```

- 退出码 **0**，stderr 空；`GET /health` 200（`protocol=1`、`features=["delta","chunks"]`、`max_sessions=4`）
- stdout：`真实端点验证通过：source=remote provider=openrouter model=qwen/qwen4-35b-a3b models=448 session=fcb276da response='可用'`
- 证据：`reg/script/script-evidence.json`（`source=remote`、`model_count=448`、`response="可用"`）

派发侧（宿主 19522，`POST /sessions` **201**、`POST /sessions/{id}/messages` **202**）：

- 父 `ea75adbe63b44de0bbae599785da6df7`、子 `fac5151d5cbe4db8a227b76e329dc678`（子日志 `session/start.entry=subagent`、`provider=openrouter`、`max_steps=8`）
- 父 `tool/result.subagent`：`turns=1`、`steps=4`、`stop_reason=MODEL_COMPLETED`；子日志 `turn/start=1`、`step/start=4`、`session/end.steps=4`（逐项相等）
- 子会话最终文本（摘要）：三个文件已依次读完，各是一句说明，「同一套测试材料」。

**判决：PASS**（证据 `reg/host-scene.json`、`reg/host/raw/*`、`reg/script/*`）

### R2 · 运行中在 `GET /sessions` 与 `GET /sessions/{id}` 能查到

轮询 `GET /sessions`（每 0.25s，38 次快照）：

| 时刻 | 子条目 |
| --- | --- |
| 19:15:48 | `status=running`、`depth=1`、`parent_session_id=ea75adbe…`、`last_seq=4`、`turns=0` |
| 19:15:50 | `running`、`last_seq=11`、`turns=0` |
| 19:15:52 | `running`、`last_seq=18`、`turns=0` |
| 19:15:53 | `running`、`last_seq=25`、`turns=0` |

- `GET /sessions/{child}` 运行中 **200**，九键与列表逐项相同；`title` 是委派任务正文折叠（不是 id 前 8 位）
- **`turns` 在 1.1 恒 0**：38 次并读里 25 次与子日志 `turn/start` 条数（1）不一致——这正是 1.1 规格写死的已知降级，被 1.2 F2 修掉（见 §2 对照）

**判决：PASS**（按 1.1 自己的规格判；「`turns` 恒 0」不是本轮失败）

### R3 · 收尾后收敛、不重复、父流不混子帧

- 收尾后 `GET /sessions`：该 id **只出现 1 条**，`status=ended`、`last_seq=29`、`turns=1`；`GET /sessions/{child}` **200** 且九字段与列表逐项相同
- 父 SSE（`/sessions/{parent}/events?from=0`）：**116 帧**，`data.session_id == 子 id` 的帧 **0** 条（子 id 只在 `tool/call` 入参与 `tool/result` 正文里作为文本出现 3 次）
- `GET /sessions/{child}/events` → **404** `SESSION_NOT_FOUND`（1.1 没有子会话直播面，符合规格）；`/history/events?from=0` → **200**，从 `seq=0 session/start` 起完整回放

**判决：PASS**

## 2. 1.2 `subagent-live-visibility`（c44714a）· 真实 provider 下的服务端半

宿主 19521；父 `b94da74a3d514222a51e27c6ad48e8f6`、子 `82e3ca6274d048b8a97c2d772cca10e8`（`entry=subagent`、`provider=openrouter`）。模型：父 2 步（第 1 步派发、第 2 步汇报），子 2 步（一次并行读三个文件 + 总结）。

| # | 观察点（任务点名的四项） | 实测 | 判决 |
| --- | --- | --- | --- |
| V1 | 运行中可见：`GET /sessions` 与 `GET /sessions/{child}` | 两条读面都 **200**；`status=running`、`depth=1`、`parent_session_id` 正确；九键不多不少；运行中 `turns=1`（与子日志 `turn/start=1` 相等） | PASS |
| V2 | 子会话直播面 `GET /sessions/{child}/events` | **200** SSE，20 帧 = 子日志 `seq` 1–19 的 19 条 durable + 1 个 `stream/end`（`seq=0` 的 `session/start` 按「送 `seq > from`」跳过）；帧 `id` 严格递增且等于 `seq`；事件集合不含 `model/delta` / `reasoning/delta` / `assistant/chunk`；`?snapshot=1` 首帧 `event: snapshot`（`status=running`、`last_seq=4`、含 `messages`），随后从 5 续到 19，末尾 `stream/end{session_ended}` | PASS |
| V3 | 收尾 404 | 子会话离开活登记表后：`GET /sessions/{child}/events` → **404** `SESSION_NOT_FOUND`；`GET /sessions/{child}` → **200**（索引里的 `ended`）；`GET /sessions/{child}/history/events?from=0` → **200** 完整回放 | PASS |
| V4 | `turns/steps` 与日志一致 | 29 次并读 **0 次不一致**（`reported_turns == log turn/start`）；收尾后列表/详情 `turns=1`；父回执 `turns=1、steps=2` 与子日志 `turn/start=1、step/start=2、session/end.steps=2` 相等 | PASS |
| V5 | 父流不被污染 | 父 SSE **137 帧**，带子 `session_id` 的帧 **0** 条；子 id 只在工具入参/结果正文里出现 3 次 | PASS |

补充读数：

- 子会话存活 4.25s（`t_child_seen` → 离开活登记表），观察窗内 `last_seq` 4 → 15 → 19，`turns` 全程 1
- 运行中 `GET /sessions/{child}/history/events?from=0` → **404**（「已结束会话的只读回放」边界未被打开）
- 子日志 20 行，与直播帧一一对应：**查询与订阅没有写子日志、没有激活子会话**（未出现合成记录或第二条 `session/start`）
- `?from=0` 返回的第一帧是 `id: 1`（`session/start` 的 `seq=0` 按「送 `seq > from`」的游标语义被跳过，与根会话同一口径）

对照（证明 1.2 修的是真问题）：同一脚本在 1.1 线上跑，运行中 `turns` 恒 0、子 `/events` 404（25/38 次与日志不符）。见 §1 R2。

**判决：PASS（真实 provider 服务端半）**

## 3. 1.3 `subagent-structured-receipt`（f67e199）

CLI：`.venv/bin/minihns run --provider openrouter --proxy <proxy> --max-steps 12 --yes -p "<prompt>" --workspace … --session-dir …`（R2d 去掉了 `--yes`，见下）。

### R1 · 成功委派

- 退出码 **0**，13.2s；父 `a7f9e0493c5642debdf05164fca3acd1`、子 `357d657589e54101973b6eeba36a5610`
- `tool/result.subagent` 恰八键：`{"receipt":1,"child_session_id":"357d6575…","status":"ok","stop_reason":"MODEL_COMPLETED","turns":1,"steps":2,"duration_ms":5872,"failure_code":null}`
- `child_session_id` == 子日志 `session_id`；`turns/steps` 与子日志 `turn/start=1、step/start=2` 相等
- `content` 三行：摘要（`子会话 … 结束（MODEL_COMPLETED）`） / `子会话最后的文本：` / 子文本（读 `inbox.md` 后一句话总结）
- 八键里没有工具入参、文件内容、环境变量或凭据（人工过一遍八个值）

**判决：PASS**

### R2 · 文档场次：让子会话读不存在的文件后收尾

- 退出码 **0**，11.1s；父 `10ae64acc49c4fef80be525e64490530`、子 `18e0ecd27b4d411e9cd3842f7014eb30`
- 实测回执：`status=ok`、`stop_reason=MODEL_COMPLETED`、`turns=1`、`steps=2`、`failure_code=null`
- `content` 9 行：摘要 / `子会话最后的文本：` / 子会话正文（先复述「路径不存在…」，再说「任务结束」）——**没有诊断段**
- 子日志：`read` 工具返回失败结果后模型照常收尾（`session/end.stop_reason=MODEL_COMPLETED`）

**判决：ISSUES**。文档把这一场写成「失败路径」（期望 `content` 里有失败摘要与诊断段），但「读不到文件」在实现里只是**工具失败结果**，不结束子会话，所以这一场永远走成功分支。**这是场次设计的问题，不是产品缺陷**：产品行为与 1.3 的规格一致（工具失败也是结果），但该场次拿不到它自称要拿的证据。

### R3 · 不派子代理

- 退出码 **0**，2.2s；父 `3a1754132f6d4b2fb5f45d4ba5d57777`；`turn/start=1`、`step/start=1`
- 父日志里**没有** `tool/result.subagent`，也没有 `subagent` 键（旧行为不变）

**判决：PASS**

### 补测（我加的；用来真正打到非成功分支）

| 场次 | 做法 | 实测回执 | 文本段 | 判决 |
| --- | --- | --- | --- | --- |
| R2b | 让模型把 `sandbox` 设为 `danger-full-access`（比父 `workspace-write` 宽） | 八键；`child_session_id=""`、`status=invalid_args`、`stop_reason=null`、`turns=-1`、`steps=-1`；父结果词 `TOOL_ARGS_INVALID` | 3 行：`子会话没有派出（invalid_args）` / `它没有留下收尾文本。` / `子会话的档位不能比父会话宽：父是 workspace-write，请求 danger-full-access` | PASS |
| R2c | 让模型把 `max_steps` 设为 1 | 八键；`stop_reason=MAX_STEPS`、`status=ok`、`turns=1`、`steps=1`（与子日志相等） | 2 行：`子会话 … 结束（MAX_STEPS）` / `它没有留下收尾文本。`（无诊断段，符合「只在确有诊断时出现」） | PASS |
| R2d | **不加 `--yes`**，子会话要求 `bash` | 八键；`status=denied_by_approval`、`stop_reason=FENCE_DENIED`、`failure_code=APPROVAL_UNAVAILABLE`、`turns=1`、`steps=1`（与子日志相等）；父结果词 `DENIED_BY_APPROVAL` | 3 行：`子会话 … 失败（APPROVAL_UNAVAILABLE）` / `它没有留下收尾文本。` / `子会话 … 被围栏拒绝（APPROVAL_UNAVAILABLE）：没有获得批准：date` | PASS |

**仍缺**：`PROVIDER_ERROR`（子会话模型调用报错）这条失败路径的真实证据。它需要故障注入（坏 base_url 只作用于子会话、或代理只断子请求），当前实现没有对子会话单独选端点的入口，本轮无法在不污染父会话的前提下构造——记为**未覆盖**，不能拿 R2b/R2c/R2d 冒充。

## 4. 未覆盖与偏差清单

1. **1.2 壳侧场次未跑**：`subagent-live-visibility-uat.md` 的 U1（画布出现子会话记录、composer 只读）与 U5（侧栏一层嵌套）是浏览器壳的观感场次，本轮任务范围是真实 provider 的服务端半，没有起壳（无 `shell/` 构建与浏览器会话）。这两条仍需 UAT 独立代理覆盖。
2. **1.1 的 UAT 骨架仍空**：`subagent-live-registration-uat.md` 的 S1–S4 是 mock 场次（含配额与取消），本轮只跑真实端点 R1–R3，没有回填那张观察表。
3. **1.3 R2 场次需改写**（见 §3 R2）。建议改成两类：①「子会话遇到工具失败但正常收尾」保留为成功路径的反例；②失败路径用 R2d 那种「无审批 → `APPROVAL_UNAVAILABLE`」或 R2b「派发前失败」，并把 `provider` 报错标成需要故障注入的 PWF 项。
   - **已按此处理（2026-12-20）**：`change/subagent-structured-receipt` 上提交 `0c69a21`，把 `docs/verification/subagent-structured-receipt-real-endpoint.md` 的 R2 替换为三条真实非成功路径（`invalid_args` / `MAX_STEPS` / `APPROVAL_UNAVAILABLE`），原「读不存在文件」记为已废弃场次，`PROVIDER_ERROR` 标「需故障注入、未验证」；`tasks.md` 的 4.1 勾为**部分完成**并注明该缺口，1.2 的 provider 那条继续不勾。未推送、未改产品代码；改动副本在 `updated-docs/`。
4. **`turns` 语义的两个口径并存**：1.1 线上运行中 `turns` 恒 0（文档已写），1.2 线上现算。1.1 归档材料里如果引用「运行中 `turns` 有进度」会与实测矛盾——归档时按 1.1 规格写。
5. **记录一致性备注**：1.1 文档把 `scripts/real-endpoint-verify.py` 记为唯一入口；该脚本本身不传 proxy，只靠 Python 的 urllib 环境代理去访问远端，而宿主侧仍需 `--proxy`。这条不算失败，但换到「环境无 `HTTP(S)_PROXY`」的机器上跑时，脚本里这条路径会变成直连。

## 5. 证据与复现

证据根目录：`qa-evidence/2026-12-20-real-endpoint/`

| 路径 | 内容 |
| --- | --- |
| `REPORT.md` | 本报告 |
| `scripts/host_scene.py` | 宿主场景驱动（1.1 / 1.2 共用；起停 host、订阅父/子 SSE、轮询读面） |
| `scripts/receipt_scene.py` / `analyse_receipt.py` | 1.3 场次驱动与日志解析（按 `session/start.parent_session_id` 分父/子） |
| `scripts/script_scene.sh` | 1.1 文档入口（`real-endpoint-verify.py`）的起停脚本 |
| `vis/host-scene.json`、`vis/host/raw/*.sse`、`vis/host/sessions/*.jsonl` | 1.2 全部读数与原始帧 |
| `reg/host-scene.json`、`reg/host/raw/*`、`reg/script/*` | 1.1 R1–R3 与脚本证据 |
| `rec/R1…R3`、`rec/R2b…R2d` | 1.3 各场次的 `sessions/*.jsonl`、stdout、stderr |
| `env-probe/` | 直连超时的失败原文 |
| `vis-scene.log`、`reg-scene.log`、`rec-scene.log` | 三场执行的完整时间线日志 |

复现（各 worktree 内）：

```bash
# 1.1 / 1.2：宿主场景（真实 provider；无 proxy 必超时）
.venv/bin/python scripts/host_scene.py --root <worktree> --mode vis \
  --run-dir /tmp/qa/runs/vis/host --port 19521 --out <evidence>.json --fresh
# 1.3：CLI 场次
.venv/bin/python scripts/receipt_scene.py --root <worktree> --out /tmp/qa/runs/rec
# 1.3 围栏拒绝：去掉 --yes，让子会话要求 bash
```

## 6. 判决汇总

- **1.1**：真实端点 R1–R3 全 PASS；此前「缺 key → BLOCKED」的归档缺口已关闭。归档还缺 UAT 骨架回填（S1–S4，mock 侧）与其余收尾项，不属本轮。
- **1.2**：合入 exp 所需的真实半（V1–V5）全 PASS；壳侧 U1/U5 仍待 UAT。
- **1.3**：R1/R3 PASS，R2 场次 ISSUES（前提不成立），补测三条非成功分支 PASS；`provider` 报错路径未覆盖，4.1 不能整条勾选。
