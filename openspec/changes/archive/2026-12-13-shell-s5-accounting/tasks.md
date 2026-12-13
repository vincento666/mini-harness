# shell-s5-accounting：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。格式：`- [ ] 1.1 …`

## 1. core 速率（`shell/src/core/metering.ts` + `tests/core/metering.test.ts`）

- [x] 1.1 `latestRate`：按 `step_id` 收 `assistant/chunk` 的首末（总口径与 `stepSpeeds` 相同，无 chunk 时退化 `model/request` → `model/response`）及 `text-delta` / `reasoning-delta` 分类首末；**只跳过 `purpose=compaction` 的单条记录，不按 `step_id` 整步排除**（全部记录都是压缩的 `step_id` 不产出速率）；顺带修 `stepSpeeds` 的整步排除缺陷。`metering.test.ts` 的纯压缩 fixture 需给响应补上 `purpose=compaction`（与内核真实形状一致），断言值保持不变。
- [x] 1.2 速率计算：总速率 `round(output / 首末 chunk 秒差)`；`reasoning_tokens>0` 且两类 delta 首末边界齐全时分列 `R`/`T`，否则 `reasoning=text=null`；`output<=0`、跨度 `<=0`、`output<reasoning_tokens` 边界按 design §3。
- [x] 1.3 定稿与 `running`：该步出现任意 `model/response`（有无 usage 均可）或 `step/end` 即定稿；`running` 仅在两者都未出现时为真，取 seq 最大的一步；定稿但无 usage 的步不显示速率。

判据：`latestRate` 单测覆盖 design §3 全表；`stepSpeeds` 既有断言不变。

## 2. core 轮账单与 CSV（同一文件 + 测试）

- [x] 2.1 `turnUsage`：以 `turn/start` 分轮、`step/start` 记步、同 `step_id` 后写替换；只输出有 `step_ids` 的轮；合计等于已报告步之和。
- [x] 2.2 完整度与压缩：压缩响应复用步 `step_id`，按同键后写替换；`complete` 只看 `step/start` 是否都有响应；`step_id` 无 `step/start` 的响应跳过；畸形 payload 不崩溃。
- [x] 2.3 `usageCsv`：固定八列、步→轮→总计行序、RFC 4180 转义、数值逐桶等于 `collectUsage`/`turnUsage`；不在函数内加 BOM。

判据：新增 fixture 断言每轮、总计与 `minihns usage` 字面值相等；坏 payload 场景不抛。

## 3. composer 速率与 hover（`shell/src/components/UsageBar.tsx` + `Composer.tsx` + 测试）

- [x] 3.1 `UsageBar` 渲染 `latestRate`：running → `…`（`data-state=running`），settled → `N tok/s` 或「思考 R tok/s · 正文 T tok/s」；null 不渲染；不显示 `0`。
- [x] 3.2 占用条 `title` 改为 `已用 / window / reserve` 三元组；`window=128000,reserve=8192` 时 title 同时含 128000 与 8192。
- [x] 3.3 `Composer` 向 `UsageBar` 传 `sessionId={currentSessionId}` 与 `foldedTurns={projection.foldedTurns}`；`foldedTurns>0` 时计量条显示「窗口合计」；replay 过滤逻辑不变。

判据：组件测试覆盖 running/settled/分列/无值；既有计量与占用断言保持绿。

## 4. 用量账单面板（新增 `shell/src/components/UsageBillPanel.tsx` + 测试）

- [x] 4.1 面板结构：`role=dialog`、总量、按轮表、按步表；「不完整」标记；`foldedTurns>0` 时显示「已折叠 N 轮」注记。
- [x] 4.2 CSV 下载：`usageCsv` + BOM + `Blob` + `<a download>`，文件名 `usage-<sessionId前8>-<yyyymmdd>.csv`；`URL.createObjectURL`/`revokeObjectURL` 成对；零 `fetch`。
- [x] 4.3 交互：点 `usage-toggle` 打开面板；Esc、关闭按钮、点遮罩关闭；行内 `usage-steps` 退役，按步明细移入面板。
- [x] 4.4 原始事件日志导出（ADR-0064）：`runtime/controller.ts` 增 `fetchHistoryRecords`（`/history/events?from=0` 读完 `stream/end`）；面板 `usage-bill-log` 下载 `events-<id8>-<yyyymmdd>.jsonl`（无 BOM、按 seq 行序、含完整 payload）；失败显示 `usage-log-error` 且不下载半截文件；等待期按钮禁用。

判据：RTL 断言面板数值、标记、下载内容与 URL 调用次数；`usage-steps` 不再存在；日志导出的 fetch 只打 history 端点一次，不影响 store 游标。

## 5. E2E 与门禁（`shell/e2e/` + 脚本）

- [x] 5.1 mock fixture 补一份含 2 轮 3 步 usage、正文/思考 delta、压缩响应的会话；同时断言与 `usage-real.jsonl` 的口径不冲突。
- [x] 5.2 `shell/e2e/s5-accounting.spec.ts`：速率 running→settled、分列、hover 三元组、打开账单、按轮/按步数值、CSV 下载内容、折叠注记、事件日志导出（含失败分支）、除日志导出外无新增网络请求。
- [x] 5.3 门禁：`cd shell && npm run test && npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`、`npx --yes openspec validate shell-s5-accounting --strict` 全绿；`git diff --stat` 确认 `src/` 为零。

## 6. 收尾四项（change 末尾固定）

- [x] 6.1 真实端点：OpenRouter 真实会话跑一轮含正文与 reasoning（若模型支持）的流式会话，导出账单并与 `minihns usage` 对账；结果写 `docs/verification/shell-s5-accounting-real-endpoint.md`。
- [x] 6.2 UAT：独立代理按 `docs/verification/shell-s5-accounting-uat.md` 跑并独立判决；表未填完不得归档。
- [x] 6.3 变异一轮：至少覆盖「速率分列条件反转」「同 step 后写替换失效」「压缩记录按整步排除」「CSV 漏 BOM/转义」「running 沿用上一步数字」「取消后仍停留 `…`」「速率接进预算判断」「日志导出漏行/乱序/失败仍下载」；记录 `docs/verification/shell-s5-accounting-mutation.md`，存活即补测。
- [x] 6.4 Learning Gate：可复用教训写 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`。
