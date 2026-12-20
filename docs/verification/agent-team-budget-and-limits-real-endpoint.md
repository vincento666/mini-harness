# C-08 真实端点验收（2026-12-21）

**端点**：OpenRouter（`--provider openrouter`，环境里的 `OPENROUTER_API_KEY`）。
**出口**：环境里有 `HTTP_PROXY` / `HTTPS_PROXY`，本仓库按 ADR-0006 **不读环境代理**，所以每次调用都显式传
`--proxy "$HTTP_PROXY"`——不传时 harness 直连会 `PROVIDER_TIMEOUT`（这条本身就是本轮实测到的行为，不是 bug）。
**基线**：`change/team-budget-and-limits`；**会话日志**：`/tmp/c08-real/sessions`、`s2`、`s3`（sandbox 内，未入库）。

## R1 · 根会话被 token 上限熔断（A2 / A3 的真实那一半）

```bash
uv run --frozen minihns run -p "说一句你好" --provider openrouter --max-steps 2 --yes \
  --proxy "$HTTP_PROXY" --config /tmp/c08-real/token.toml \
  --workspace /tmp/c08-real/ws --session-dir /tmp/c08-real/sessions
# token.toml: reasoning_effort = "off"  +  [team.budget] max_tokens = 60
```

实测（会话 `0f5ad60056664f4592d80c6f43b5c3f6`）：

```
0 session/start {'entry': 'run', 'sandbox': 'workspace-write', 'approval': 'auto'}
1 turn/start    {'turn_id': 's1', 'sandbox': 'workspace-write', 'approval': 'auto'}
2 step/start    {'step_id': 't1'}
5 model/response{'usage': {'input_tokens': 4534, 'output_tokens': 30, 'reasoning_tokens': 20}}
6 step/end      {'step_id': 't1', 'stop_reason': 'TEAM_BUDGET_EXCEEDED'}
7 turn/end      {'turn_id': 's1', 'stop_reason': 'TEAM_BUDGET_EXCEEDED', 'steps': 1}
8 session/end   {'stop_reason': 'TEAM_BUDGET_EXCEEDED', 'steps': 1}
退出码 6；stderr: TEAM_BUDGET_EXCEEDED: token 4564 超过上限 60
```

判定：`step/end` / `turn/end` / `session/end` 三处同词；其后没有新的 `step/start`；无 `error/fence`、无
`error/context`；`turn/start` 的 `sandbox` / `approval` 与改动前相同；退出码 6。**PASS**。

## R2 · 根会话 + 1 个成员，成员被熔断而父结果不是完成（A5 的真实那一半）

```bash
uv run --frozen minihns run -p "用 subagent 派一个成员去读 a.md 并让它读完再总结（max_steps 5）；拿到成员结果后用一句话总结" \
  --provider openrouter --max-steps 6 --yes --proxy "$HTTP_PROXY" \
  --config /tmp/c08-real/steps2.toml --workspace /tmp/c08-real/ws --session-dir /tmp/c08-real/s3
# steps2.toml: reasoning_effort = "off"  +  [team.budget] max_steps = 2
```

实测（父 `20dc741f7769447c9990ec3a0f06e2cc`、子 `c46bc634f17144faa339e1e315b0e0dd`）：

```
父 7  tool/result {'outcome': 'TOOL_IO_FAILED',
                   'subagent': {'status': 'io_failed', 'stop_reason': 'TEAM_BUDGET_EXCEEDED',
                                'turns': 1, 'steps': 2, 'failure_code': 'TEAM_BUDGET_EXCEEDED'}}
父 8  step/end    {'stop_reason': 'TOOL_CALLS'}          # 父拿到结果后照常继续
父 15 step/end    {'stop_reason': 'TEAM_BUDGET_EXCEEDED'} # 父自己的第二步达到 team max_steps=2
父 16 turn/end / 17 session/end 同词；退出码 6
子 8  step/end    {'stop_reason': 'TOOL_CALLS'} → 13 step/end {'stop_reason': 'TEAM_BUDGET_EXCEEDED'}
子 14 turn/end / 15 session/end 同词
```

判定：子会话以预算词收尾；父的 `tool/result` 是 `TOOL_IO_FAILED`、`subagent.stop_reason` 是本词、状态落在既有
`SubagentStatus` 内（没有第二套词表）；父轮**继续跑了自己的下一步**（`step/start` 两条）；父日志无 `error/abort`。
父在这一步之后也撞上了同一条步数上限（两侧**各自**记账，上限相同），这是 design §7 第 3 条的已知行为。**PASS**。

## R3 · 关闭时零回归（真实端点）

同一条 R1 命令去掉 `--config`（不配 `[team.budget]`）：

```bash
uv run --frozen minihns run -p "说一句你好" --provider openrouter --max-steps 2 --yes \
  --proxy "$HTTP_PROXY" --workspace /tmp/c08-real/ws --session-dir /tmp/c08-real/s4
```

判定以 `step/end` / `session/end` 为 `MODEL_COMPLETED`、退出码 0 为准。实测：

```
6 step/end    MODEL_COMPLETED
8 session/end MODEL_COMPLETED
退出码 0
```

判定：没有 `[team.budget]` 时收尾词与退出码与改动前一致（`MODEL_COMPLETED` / 0），日志里没有多出来的判定痕迹。**PASS**。

## 状态与未覆盖

- R1、R2、R3 **已跑**，证据如上（会话 id 与字段原文）。
- R3 见上（`MODEL_COMPLETED` / 退出码 0）。其余端到端场次（U1–U5）见 `docs/verification/agent-team-budget-and-limits-uat.md`（UAT 交独立代理执行与判决）。
- **壳显示**（原缺口，2026-12-21 补）：`shell/src/core/groups.ts` 的 `STOP_LABEL` 与 `shell/src/core/notify.ts`
  的 `STOP_REASON_TEXT` 各加一条「团队预算超限」；判据 `shell/tests/groups.test.ts::熔断轮显示失败态，不是已完成`
  与 `notify.test.ts` 文案表该行。红证：删掉 `STOP_LABEL` 那一行后该判据变红（`1 failed | 24 passed`），加回即绿。
  `npm run typecheck`（tsc）exit 0；`npx vitest run` 84 文件 / 688 条全绿。**壳侧不做真实端点**：它读的是同一条日志，判据在 reducer 层。
