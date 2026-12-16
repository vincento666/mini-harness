# shell-resume-on-open：proposal

> 基线：`docs/prd-web-shell.md` §5 F2「历史打开（v0.8 修 D2）：**同进程**已结束会话 = `POST /resume` → 直接续聊（语义：打开即继续）」、§5 F13；`openspec/specs/web-shell/spec.md`「已结束会话只读回放」「历史会话续聊（resume）」「历史回放与列表呈现」「子代理呈现与父会话目录」；现状见 `docs/verification/shell-v6-visual-alignment-uat.md`。

## 决策状态与实施默认（2026-12-15 提出，2026-12-16 修正表述）

用户明确要求去掉「已结束会话 / 只读回放 / 继续此会话」这套不合理 UI。围绕具体替换语义，实施时采用以下两条推荐默认：

1. **打开已结束的顶层会话 = 自动恢复**：点击即 `POST /api/sessions/{id}/resume`，恢复成正常活会话；不出现「只读回放」徽标、只读说明与「继续此会话」按钮；恢复失败提示错误并回退历史，不恢复旧的只读态 UI。
2. **子代理子会话保持只读查看**：不自动 `/resume`；去掉会话头的「只读回放」徽标与只读说明文案，只保留 composer 的只读原因说明。

原 AskUserQuestion 弹窗因平台 502 中断，未取得用户对这两条细分的明确选择；后续「继续执行 / 继续完成」指令按继续推进处理，但不追写为「弹窗已选定」或「人裁已定」。

## 做什么

- 打开 `status === "ended"` 的顶层会话（`depth === 0`）时，壳自动发一次 `POST /api/sessions/{id}/resume`；成功后走既有活会话路径（snapshot 基线 → 无游标全量 durable 回放），无需再点任何按钮。
- 恢复失败时在 composer 区显示既有 `resume-error` 文案与「重试」（`resume-retry`），并用 `/history/events?from=0` 回退加载历史内容（不显示「回放完成」终态）；输入保持禁用。
- 删除 `readonly-badge`（会话头）、`composer-ended` 只读条与 `composer-resume`「继续此会话」按钮；composer 禁用态按原因改 placeholder（自动恢复中「正在恢复会话…」/ 失败「会话已结束」/ 子代理「子代理会话（只读查看）」）；enabled 状态下的权限 / 模型 chip `title` 不再承诺「恢复后才能切换」。
- 子代理子会话（`depth > 0`）点击仍走 `/history/events?from=0` 只读查看，**不**自动 resume。
- 主规格对应 Requirement 以 delta 修订（REMOVED / ADDED / MODIFIED）；`docs/prd-web-shell.md` F2/F13 同步。

## 不做什么

- 不改 host / `src/mini_harness` / 协议：`protocol` 仍为 `1`，不新增端点、durable 事件类型或日志字段（`POST /resume`、`/history/events` 均既有）。
- 不自动重发最后一条消息、不自动起新轮；恢复成功后只是普通 `idle` 会话，等人输入。
- 不改左栏会话行与菜单、会话头其余字段、子代理目录数据源、运行中子会话「不伪造」语义、既有错误码分类。
- 不给子会话提供恢复入口，也不为跨重启恢复失败新增其他恢复通道。

## DSH 对照

- **无同名机制（无对照）**：DSH 0.3.0-rc.2 包文档 `@deepseek-ai/dsh-workspace`（`workspace_workspace.md` §Hiding and restoring sessions）只有一句「continues the conversation from a regularly ended log」，说的是隐藏会话恢复后可直接续聊，不是本 change 的「已结束 → 自动 `POST /resume`」机制，也没有对应赋值点可指，**不作为对齐证据**。
- 本 change 的行为依据是 `docs/prd-web-shell.md` §5 F2「历史打开（v0.8 修 D2）…打开即继续」与上述实施默认；DSH 文档没有「只读回放徽标 / 只读条 / 继续按钮」这套 mini 自有 UI（无对照，删除）。
- `POST /resume` 与失败分类沿用既有，无对照。

## 风险与代价

- 「打开」从只读浏览变成有副作用的 `POST /resume`：点开即占用 host 会话句柄（受既有 `MAX_SESSIONS` 上限约束，与打开其它会话同量级）；`SESSION_BUSY` / `SESSION_NOT_FOUND` / `WORKSPACE_MISSING` 等失败不再静默，显示既有分类文案并提供重试。
- 子会话仍为只读、且不再有可见的只读徽标，仅由禁用 composer 的 placeholder 说明；不提供子会话续聊（宿主不保证重装配保留父子字段，见实施默认 2）。
