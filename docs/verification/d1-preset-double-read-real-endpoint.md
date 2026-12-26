# D1 preset 双读：真实端点记录（收尾证据，不是产品代码）

> **证据批次说明（重建）**：本批证据的原始日志在 sandbox `/tmp` 回收后，于 2026-12-26 15:21–15:23（Asia/Shanghai）用同一批驱动脚本重跑重建；重建依据 head `76544744`（本条标注提交的父提交）。脚本版本：`d1_real_run.py` sha256 前 12 位 `63a54b6ea507`、`d1_uat_run.py` `792d88632728`、`d1_u1_compare.py` `30a6bac145ae`。U1 对照 json 属重建批次，本次标注未改其内容；本记录正文未直接引用它（对照结论见 `uat.md`）。

**结论：PASS**（2026-12-26；执行与判决：测试工程师，独立于实现方）。五个观察项全部满足，证据见下。

## 版本与前提

- 被测版本：`c7877e8a9d051847994586154ab4f52ffc2e8fba`（PR #201 head；`git ls-remote origin refs/pull/201/head` 实测一致；`git diff --shortstat 1140016..c7877e8` = `12 files changed, 379 insertions(+), 41 deletions(-)`）。
- 端点：`--provider deepseek`，`base_url = https://api.deepseek.com`，密钥只走环境变量 `DEEPSEEK_API_KEY`（不打印、不进 argv）；出口显式 `--proxy http://127.0.0.1:18080`（harness 不读 `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`）。
- 模型探针：先 `GET /models`（带密钥、经代理）得 `["deepseek-flash", "deepseek-v4-pro"]`，各发一次单请求 completion 均可用。本次取 **`<A> = deepseek-v4-pro`**（`explorer` 绑定）、**`<B> = deepseek-flash`**（根会话，`legacy` 继承）。附注：`deepseek-chat` / `deepseek-reasoner` 也被该端点接受，但响应 `model` 均为 `deepseek-flash`（别名），因此选端点实际列出的两个模型，保证 A≠B。

## 配置（两表并存）

问题单只列了 v1 的 `legacy`；但观察项 ④ 要求出现 `config.preset_conflict`，而该告警只在**同名 id 同时存在于两表**时触发，故按「两表并存」补了同名 `[subagent.presets.explorer]`（v2 胜出）。完整配置（`/tmp/d1-real/mini.config.toml`）：

```toml
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-v4-pro"

[subagent]
allowed_presets = ["explorer", "legacy"]

[subagent.presets.explorer]
tools = ["read", "glob"]
persona = "旧表"

[subagent.presets.legacy]
tools = ["read"]
```

## 跑法

根会话经 `minihns host --http` 启动（team 工具只在宿主会话挂载），命令：

```bash
MINIHNS_HOST_TOKEN=d1-real-endpoint-token-0123456789abcdef \
  uv run --frozen minihns host --http --host 127.0.0.1 --port <free> \
  --config /tmp/d1-real/mini.config.toml \
  --provider deepseek --model deepseek-flash --proxy http://127.0.0.1:18080 \
  --session-dir /tmp/d1-real/sessions --allow-auto-approval
```

`POST /sessions`（body：`{"workspace": "/tmp/d1-real/ws", "approval": "auto"}`）建根会话后，`POST /sessions/{id}/messages` 发一条消息，要求模型依次调用 `team_spawn(name="explorer1", preset="explorer", task="只回复 OK，不要调用任何工具。")`、`team_spawn(name="legacy1", preset="legacy", task="只回复 OK，不要调用任何工具。")`，再对两名成员各 `wait_agent` 一次，最后回复 `ALL_DONE`。驱动脚本 `/tmp/d1_real_run.py`（退出码 0，host 优雅退出码 0）。

## 五个观察项（实测）

| # | 观察项 | 实测（会话日志 / stderr 原文） | 判决 |
|---|---|---|---|
| ① | 两个成员都能派生 | 根会话 `e16a57dede9e4a9ea964062c241de372`：两次 `tool/call team_spawn`（`preset=explorer`、`preset=legacy`）均得 `tool/result outcome=OK`，内容分别为 `成员已创建：dd1d56e4239b4d3d823edfca5c9ece27` 与 `成员已创建：09ce31707d0b47d68bc3345ee6eb1f9b`；两份子日志都有 `session/start` 与 `turn/end stop_reason=MODEL_COMPLETED`（`turn/end` 在 seq 7、`session/end` 在 seq 8） | PASS |
| ② | `explorer` 的 `model/request.model` 是 `<A>` | `dd1d56e4….jsonl`：`session/start` 的 `preset=explorer`、`tools=["read"]`、`model=deepseek-v4-pro`；`model/request` seq 4 的 `model=deepseek-v4-pro`、`provider=deepseek`、`base_url=https://api.deepseek.com`、`api_key_env=DEEPSEEK_API_KEY`（与父逐字相同） | PASS |
| ③ | `legacy` 继承 `<B>` | `09ce3170….jsonl`：`session/start` 的 `preset=legacy`、`tools=["read"]`、`model=deepseek-flash`；`model/request` seq 4 的 `model=deepseek-flash`、端点三项与父逐字相同 | PASS |
| ④ | stderr 有 `config.preset_deprecated` 与 `config.preset_conflict` 各一行 | `/tmp/d1-real/host.stderr.log` 两行原文见下，`grep -c` 各恰好 **1** | PASS |
| ⑤ | 会话日志里 `config.preset` 出现 0 次 | `grep -c config.preset /tmp/d1-real/sessions/*.jsonl`：根 `e16a57de….jsonl` = 0、`09ce3170….jsonl` = 0、`dd1d56e4….jsonl` = 0 | PASS |

## 原始证据

`/tmp/d1-real/host.stderr.log`（除「host 监听」与「工作区」两行外全文）：

```json
{"event": "config.preset_deprecated", "key": "[subagent.presets]", "presets": ["explorer", "legacy"], "replacement": "[team.presets]"}
{"event": "config.preset_conflict", "preset": "explorer", "winner": "[team.presets]", "shadowed": "[subagent.presets]"}
```

会话日志摘录（`/tmp/d1-real/sessions/`）：

```
# 根 e16a57dede9e4a9ea964062c241de372（entry=host, provider=deepseek, model=deepseek-flash）
seq5   model/request  model=deepseek-flash provider=deepseek
       tool/call team_spawn {"name": "explorer1", "preset": "explorer", "task": "只回复 OK，不要调用任何工具。"}
       tool/call team_spawn {"name": "legacy1",   "preset": "legacy",   "task": "只回复 OK，不要调用任何工具。"}
       tool/result OK 成员已创建：dd1d56e4239b4d3d823edfca5c9ece27
       tool/result OK 成员已创建：09ce31707d0b47d68bc3345ee6eb1f9b
seq182 turn/end      MODEL_COMPLETED steps=3
seq183 session/end   MODEL_COMPLETED steps=3

# 子 dd1d56e4239b4d3d823edfca5c9ece27（entry=subagent, preset=explorer, depth=1, tools=["read"]）
seq0   session/start model=deepseek-v4-pro provider=deepseek base_url=https://api.deepseek.com api_key_env=DEEPSEEK_API_KEY
seq4   model/request model=deepseek-v4-pro provider=deepseek
seq7   turn/end      MODEL_COMPLETED steps=1
seq8   session/end   MODEL_COMPLETED steps=1

# 子 09ce31707d0b47d68bc3345ee6eb1f9b（entry=subagent, preset=legacy, depth=1, tools=["read"]）
seq0   session/start model=deepseek-flash provider=deepseek base_url=https://api.deepseek.com api_key_env=DEEPSEEK_API_KEY
seq4   model/request model=deepseek-flash provider=deepseek
seq7   turn/end      MODEL_COMPLETED steps=1
seq8   session/end   MODEL_COMPLETED steps=1
```

## 复现与产物位置

- 产物：`/tmp/d1-real/{mini.config.toml,host.stderr.log,host.stdout.log,sessions/*.jsonl}`；驱动脚本 `/tmp/d1_real_run.py`。
- 检查命令：`grep -c config.preset /tmp/d1-real/sessions/*.jsonl`（应为 0）；`grep -c config.preset_deprecated /tmp/d1-real/host.stderr.log`、`grep -c config.preset_conflict /tmp/d1-real/host.stderr.log`（各为 1）。
- `/tmp` 是本 sandbox 临时目录；按上面的配置与命令可原样重建。

## 限制与边界

- 端点响应的 `model` 字段：`deepseek-v4-pro` 回 `deepseek-v4-pro`、`deepseek-flash` 回 `deepseek-flash`；`deepseek-chat` / `deepseek-reasoner` 是别名（都回 `deepseek-flash`），未用它们充当两个模型。
- 本轮只覆盖真实端点这一半；UAT U1–U4 另见 `docs/verification/d1-preset-double-read-uat.md`：U4 期望已按用户 2026-12-26 裁决（选 (a)）修订为 ADR-0079 语义并改判 **PASS**（首轮 ISSUES 记录保留），UAT 总判决 PASS，6.7 已完成并勾选（证据分支 `evidence/d1-preset-double-read-6.7@0acd84e`）。
