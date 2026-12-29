# subagent-structured-receipt：真实端点验收

- 状态：**完成（2026-12-21，R2d 故障注入补齐）**——R1 / R3 与四条非成功路径（`invalid_args`、`MAX_STEPS`、`APPROVAL_UNAVAILABLE`、`PROVIDER_ERROR`）全部实测通过，无非成功路径缺口。
- 分支 / commit：R1 / R3 / R2a–R2c 在 `change/subagent-structured-receipt@f67e199`；R2d 在 `exp/agent-team-0.1.5@6c8bd91` 上补（2026-12-21，本轮只改本文档，产品代码零改动）。
- 端点 / 模型：OpenRouter `https://openrouter.ai/api/v1`、`qwen/qwen4-35b-a3b`（预设 `openrouter`，密钥变量 `OPENROUTER_API_KEY`）。
- 网络口径：本沙箱设了 `HTTP(S)_PROXY`，而 harness 按 ADR 忽略环境代理，打到真实端点时**必须显式传 `--proxy "$HTTPS_PROXY"`**；不传的实测原文是 `PROVIDER_TIMEOUT: 无法联网：https://openrouter.ai/api/v1 超时`（退出码 1）。R2d 的请求端在本机（`--base-url 127.0.0.1`），不传 `--proxy`，上游转发由桩自己走 `HTTPS_PROXY`。
- 证据位置：仓库外 `qa-evidence/2026-12-20-real-endpoint/rec/`（第一二轮的 `sessions/*.jsonl`、stdout/stderr、驱动脚本）与本轮 `qa-evidence/2026-12-21-provider-error/`（桩 `stub_provider.py`、桩请求记录 `stub.jsonl`、双份会话日志、`jq` 输出、断言脚本与输出），均未入库，避免把运行日志塞进 change；本轮已导出到共享盘 `structured-receipt-provider-error-20261221/`。

## 首轮记录（2026-12-20，缺密钥，保留）

- 时间：2026-12-20（GMT+8），分支 `change/subagent-structured-receipt@88e0c2ec`。
- 原因：本沙箱没有 provider 密钥（`DEEPSEEK_API_KEY` 等均未注入），`minihns run --provider deepseek` 无法起真实模型调用；按 AGENTS.md「缺 key 时记 BLOCKED」，本轮不伪造读数。
- mock 一侧：全量门禁 1559 passed / 29 skipped、`TOTAL 94.23%`；回执的八键、三段文本、派发前失败、坏日志、CLI 历史路径都有 mock 判据。**mock 全绿不算验收**。
- 当时的 R1–R3 场次骨架已被第二轮实测替换，原文意图保留在下方「已废弃场次」一节。

## 第二轮实测（2026-12-20，有密钥）

命令模板（每场独立工作区与会话目录）：

```bash
.venv/bin/minihns run --provider openrouter --proxy "$HTTPS_PROXY" \
  --max-steps 12 --yes -p "<prompt>" \
  --workspace <run>/ws --session-dir <run>/sessions
```

### 场次与观察

| # | 场次 | 操作 | 实测值 | 判决 |
|---|---|---|---|---|
| R1 | 成功委派 | 父会话派子会话读 `inbox.md` 并一句话总结 | 退出码 **0**、13.2s；父 `a7f9e049…`、子 `357d6575…`；回执恰八键 `{"receipt":1,"child_session_id":"357d657589e54101973b6eeba36a5610","status":"ok","stop_reason":"MODEL_COMPLETED","turns":1,"steps":2,"duration_ms":5872,"failure_code":null}`；`child_session_id` == 子日志 `session_id`；`turns/steps` 与子日志 `turn/start=1、step/start=2` 相等；`content` 三行：`子会话 … 结束（MODEL_COMPLETED）` / `子会话最后的文本：` / 文本 | **PASS** |
| R2a | 派发前失败（档位宽于父） | 让模型把 `sandbox` 设为 `danger-full-access`（父 `workspace-write`） | 退出码 **0**、4.4s；`{"receipt":1,"child_session_id":"","status":"invalid_args","stop_reason":null,"turns":-1,"steps":-1,"duration_ms":3,"failure_code":null}`；父结果词 `TOOL_ARGS_INVALID`；`/sessions` 没有子条目、`sessions/` 没有第二份日志；`content` 三行：`子会话没有派出（invalid_args）` / `它没有留下收尾文本。` / `子会话的档位不能比父会话宽：父是 workspace-write，请求 danger-full-access` | **PASS** |
| R2b | 子会话步上限（非成功收尾） | 让模型把 `max_steps` 设为 1，任务要读三个文件 | 退出码 **0**、8.1s；子 `c2b71382…`；`{"receipt":1,"child_session_id":"c2b71382c4bb4792b69b29d8556489f6","status":"ok","stop_reason":"MAX_STEPS","turns":1,"steps":1,"duration_ms":1587,"failure_code":null}`；子日志 `turn/start=1、step/start=1`、`session/end.stop_reason=MAX_STEPS`；`content` 两行：`子会话 … 结束（MAX_STEPS）` / `它没有留下收尾文本。`（无诊断段：`detail` 为空时按设计不出现） | **PASS** |
| R2c | 围栏拒绝（无审批） | **去掉 `--yes`**，子会话要求 `bash -c date` | 退出码 **0**（receipt `duration_ms=2418`）；子 `32aa6e71…`；`{"receipt":1,"child_session_id":"32aa6e71d6994f8a9eca32ed0f8253c5","status":"denied_by_approval","stop_reason":"FENCE_DENIED","turns":1,"steps":1,"duration_ms":2418,"failure_code":"APPROVAL_UNAVAILABLE"}`；父结果词 `DENIED_BY_APPROVAL`；子日志 `turn/start=1、step/start=1`、`session/end.stop_reason=FENCE_DENIED`；`content` 三行：`子会话 … 失败（APPROVAL_UNAVAILABLE）` / `它没有留下收尾文本。` / `子会话 … 被围栏拒绝（APPROVAL_UNAVAILABLE）：没有获得批准：date` | **PASS** |
| R3 | 不派子代理 | `-p "不要派子代理，直接用一个词回答：ok" --yes` | 退出码 **0**、2.2s；父 `3a175413…`；`turn/start=1、step/start=1`；父日志**没有** `tool/result.subagent`，也没有 `subagent` 键 | **PASS** |

### 已废弃场次：原 R2「让子会话读不存在的文件后收尾」

实测（`rec/R2`，退出码 0、11.1s）：子会话把 `read` 的「路径不存在」当成**工具失败结果**，随后照常收尾——回执是 `status=ok、stop_reason=MODEL_COMPLETED、turns=1、steps=2、failure_code=null`，`content` 是成功段（摘要 / `子会话最后的文本：` / 子会话正文），**没有诊断段**。

结论：这一场在实现里永远走成功分支（工具失败也是结果，与规格一致），拿不到它自称要拿的失败证据。**这是场次设计缺陷，不是产品缺陷**；已用 R2a / R2b / R2c 三条真实非成功路径替换，本条不再重跑。

### R2d 子会话模型调用失败（`PROVIDER_ERROR`，2026-12-21 故障注入）

上一轮把这一条记成「未验证」，理由是 `subagent` 入参没有 model / base_url / proxy 覆盖、父级 `--proxy` 无法只作用于子会话。改用**本地端点桩**后这个缺口可以补上，且不改仓库代码、不写密钥。

注入方式：`minihns run --base-url http://127.0.0.1:59343/v1` 指向本地桩。子会话继承父的**同一个 provider 实例**（`src/mini_harness/tools/subagent.py:250` 的 `provider=parent.provider`），所以桩按**请求形状**分流，而不是按端口：

- 消息条数 > 2 → 父的后续步骤（历史里有 `assistant` / `tool`）→ 转发真端点；
- 消息条数 == 2 且首条 user 逐字等于父启动提示词 → 父的首步 → 转发真端点；
- 其余（= 子会话首步与它的重试）→ 一律回 `500` + `{"error":{"message":"stub injected failure: …"}}`。

命令（工作区里放一份 `inbox.md`；`--yes` 免审批；不传 `--proxy`）：

```bash
.venv/bin/minihns run --provider openrouter --base-url http://127.0.0.1:59343/v1 \
  --max-steps 12 --yes -p "<启动提示词：调一次 subagent，task 逐字为「读取 inbox.md，用一句话概括它的内容」，拿到结果就收尾>" \
  --workspace /tmp/qa-ue/run2/ws --session-dir /tmp/qa-ue/run2/sessions
```

实测（退出码 **0**、6s；父 `2ab039fd…`、子 `83996eab…`）：

| 观察点 | 实测值 | 判决 |
|---|---|---|
| 注入只打在子会话 | 桩 4 条请求：父的两条（2 条消息 / 4 条消息）转发且上游 `200`，子会话同一份请求体连打两次 `500`（首发 + 一次重试，与 `model/retry{attempt:1,status:500}` 对上） | **PASS** |
| 父 `tool/result` 以 `PROVIDER_ERROR` 收尾 | `{"receipt":1,"child_session_id":"83996eabd3ae438ba66648a6fc42420c","status":"io_failed","stop_reason":"PROVIDER_ERROR","turns":1,"steps":1,"duration_ms":82,"failure_code":"PROVIDER_HTTP_STATUS"}`——恰八键、`receipt==1`、`turns/steps` 与子日志 `turn/start=1`/`step/start=1` 相等 | **PASS** |
| 正文三段、不带成功字段 | 三行：`子会话 … 失败（PROVIDER_HTTP_STATUS）` / `它没有留下收尾文本。` / `子会话 … 的模型调用失败（PROVIDER_HTTP_STATUS）：HTTP 500：stub injected failure: child session provider call refused`；无「子会话最后的文本：」段，结果词 `TOOL_IO_FAILED`，`tool/result` 顶层只有 `content/outcome/step_id/subagent/tool_call_id` | **PASS** |
| 子日志尾与错误一致 | 子日志无 `model/response`、无 `tool/call`；`error/model.code=PROVIDER_HTTP_STATUS`、`step/end` 与 `turn/end` 与 `session/end` 都是 `PROVIDER_ERROR`，最后一条正是 `session/end` | **PASS** |
| 父轮不崩 | `step/end` 依次 `TOOL_CALLS` → `MODEL_COMPLETED`，`turn/end{tool_calls:1}`、`session/end=MODEL_COMPLETED`，`tool/result` 之后父还发过一次模型请求 | **PASS** |

桩自己的一处缺陷也记在这里：首次试跑（`run1`）把父首步误判成子会话流量——CLI 会去掉 `-p` 末尾的换行，桩却按带换行的原文比对——父当场 `PROVIDER_HTTP_STATUS`、退出码 1。桩改成两侧 `rstrip("\n")` 后重跑得到上表读数；**这是桩的缺陷，不是产品缺陷**。

### 为什么用 500，而不是「连接直接断开」

`PROVIDER_TRANSPORT` / `PROVIDER_TIMEOUT` 在 `src/mini_harness/loop/turn_loop.py:128` 属于 `NETWORK_FAILURE_CODES`，子会话命中后收尾是 `NETWORK_ERROR`（父结果词也是 `NETWORK_ERROR`），**不是**本场要的 `PROVIDER_ERROR`；`PROVIDER_ERROR` 只由上游**返回错误状态**（5xx / 4xx）触发。断开只能覆盖网络那一支，两支不互相替代。网络那一支本轮仍未实测（如实记账，见「结论」）。

## 判据

- 每条回执都能用 `jq` 从日志里读出，且 `receipt == 1`、键集合恰八键；
- `turns` / `steps` 与子日志 `turn/start`、`step/start` 条数逐项相等；`child_session_id` 等于子日志 `session_id`（派发前失败时为 `""`，计数 `-1`）；
- 失败场次要能逐项对上子日志：`stop_reason` 等于子日志 `session/end.stop_reason`，`failure_code` 等于 `error/model.code`；
- `content` 的分段顺序按 `docs/verification/subagent-structured-receipt-dsh-review.md` 的四段：摘要 / 收尾文本段 / 诊断段（只在确有诊断时出现）；
- 回执里没有任何工具入参、文件内容、环境变量或凭据（人工过一遍八个值）。

## 结论

- R1 / R3 与 R2a / R2b / R2c / R2d 全部 **PASS**（真实端点；R2d 是真实端点 + 本地桩只对子会话注入 500，父会话两次请求都真的到了 OpenRouter，非 mock）。
- `PROVIDER_ERROR` 已实测（R2d）：回执 `stop_reason=PROVIDER_ERROR`、`failure_code=PROVIDER_HTTP_STATUS`，正文三段且无成功字段，子日志尾 `session/end` 与该错误一致，父轮照常收尾。1.3 的非成功路径**不再有缺口**。
- `tasks.md` 的 **4.1** 可按完成勾选、**1.2** 的 provider 那条也补齐了真实端点证据——本轮只改本文档，`tasks.md` 的勾选由 change 所有者同步。
- 仍未实测（如实记账，不写通过）：① 子会话层 `NETWORK_ERROR`（上游不可达 / 断流）——与 R2d 是不同分支，需另一次断网或坏端点注入；② 取消（`ABORTED`）路径按设计**不带回执**，本轮不再实测。
