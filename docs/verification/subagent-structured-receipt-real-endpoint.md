# subagent-structured-receipt：真实端点验收

- 状态：**部分完成（2026-12-20 第二轮，有真实密钥）**——R1 / R3 与三条非成功路径（`invalid_args`、`MAX_STEPS`、`APPROVAL_UNAVAILABLE`）实测通过；`PROVIDER_ERROR` 需故障注入，**未验证**。
- 分支 / commit：`change/subagent-structured-receipt@f67e199`（本轮只改本文档与 `tasks.md` 的 4.1，产品代码零改动）。
- 端点 / 模型：OpenRouter `https://openrouter.ai/api/v1`、`qwen/qwen4-35b-a3b`（预设 `openrouter`，密钥变量 `OPENROUTER_API_KEY`）。
- 网络口径：本沙箱设了 `HTTP(S)_PROXY`，而 harness 按 ADR 忽略环境代理，**必须显式传 `--proxy "$HTTPS_PROXY"`**；不传的实测原文是 `PROVIDER_TIMEOUT: 无法联网：https://openrouter.ai/api/v1 超时`（退出码 1）。
- 证据位置：仓库外 `qa-evidence/2026-12-20-real-endpoint/rec/`（各场次的 `sessions/*.jsonl`、stdout/stderr、驱动脚本），本轮未入库，避免把运行日志塞进 change。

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

### 未验证：`PROVIDER_ERROR`

子会话模型调用报错这条路径需要**故障注入**才能稳定触达（只让子请求打到坏端点/断网，而不污染父会话）。当前 `subagent` 入参没有 model / base_url / proxy 覆盖（只有 `task` / `max_steps` / `sandbox` / `agent_preset`），`minihns run` 的 `--proxy`、`--base-url` 又是父会话级，无法单独作用于子会话。因此：

- **`PROVIDER_ERROR` 在真实端点上未验证**（mock 只覆盖到「夹具耗尽」那条，不能替代）；
- **1.3 验收口径**：这一条必须写「未验证」，不得写成通过；
- 要补它，先要有「子会话专用端点/代理注入」或一次可控的断网窗口；在此之前不得把它记成通过。

## 判据

- 每条回执都能用 `jq` 从日志里读出，且 `receipt == 1`、键集合恰八键；
- `turns` / `steps` 与子日志 `turn/start`、`step/start` 条数逐项相等；`child_session_id` 等于子日志 `session_id`（派发前失败时为 `""`，计数 `-1`）；
- `content` 的分段顺序按 `docs/verification/subagent-structured-receipt-dsh-review.md` 的四段：摘要 / 收尾文本段 / 诊断段（只在确有诊断时出现）；
- 回执里没有任何工具入参、文件内容、环境变量或凭据（人工过一遍八个值）。

## 结论

- R1 / R3 与 R2a / R2b / R2c 全部 **PASS**（真实端点，非 mock）。
- `PROVIDER_ERROR` **未验证**，需故障注入。
- 因此 `tasks.md` 的 **4.1 只按「部分完成」勾选**，缺口即上一条；`tasks.md` 的 1.2（失败路径逐条）在 provider 那条补齐前也不整条勾选。
