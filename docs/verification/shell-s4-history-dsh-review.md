# shell-s4-history — 第一道：契约与对齐复核

- **复核对象**：`openspec/changes/shell-s4-history`（分支 `change/shell-s4-history`）。
- **复核日期**：2026-12-11。
- **复核角色**：与撰写者不共享上下文的独立子代理（`general-purpose`，两次独立会话）。
- **基线**：`docs/prd-web-shell.md` §4.1/§4.2/F2/§9、`docs/process/devops-loop.md` §0.4、`src/mini_harness/session/host.py` 的 `resume_session`/`_reassemble_session`、`docs/verification/shell-ux-audit-2026-12-11.md`、`docs/verification/host-history-access-dsh-review.md`（DSH handle-based persistence 锚）。

## 第一轮：GAPS（1 轮 / 共 2 轮）

| 项 | 结论 | 要点 |
|---|---|---|
| ① 可追溯 | GAP | 判据 3 的 280px 无一手出处；行为 1 端点名不完整 |
| ② 可证伪 | GAP | 坏法 2 只钉了 disabled 形状，未钉「状态不被覆盖」；相对时间无固定值 |
| ③ 坏法覆盖 | PASS | 5 条均可被判据杀死 |
| ④ 范围 | GAP | spec 的「切换清错」「只读不越权」「跨重启」缺判据或未列 deferred |
| ⑤ 可读 | PASS | — |
| ⑥ 对齐 | GAP | 宿主把 `SESSION_BUSY` 与 `WORKSPACE_MISSING` 都映射为 HTTP 409；按状态码断言会误判 |

处理：判据 3 改自定阈值（300px，注明非 PRD 定值）；失败分类改为按 `ApiError.code` 并补 `WORKSPACE_MISSING` / 未知码；补「resuming 重入守卫」「selectSession 清错」「只读不越权」三条判据；端点写全；相对时间给固定值。

## 第二轮：GAPS（仅剩一致性）

| 项 | 结论 | 要点 |
|---|---|---|
| ①②④ | GAP | 300px 与 spec 场景、UAT 的 280px 不一致；tasks 5.1/6.3 仍用状态码与旧条数；「resume 后不得走 `/history/events`」无判据 |
| ③⑤⑥ | PASS | 按 code 分支与宿主失败表一致 |

处理（机械修正，不再开第三轮——规则上限两轮）：spec 场景与 UAT 统一 300px；tasks 5.1 改为按 code 断言、6.3 改为 7 条；契约新增「resume 后不再请求 `/history/events`」判据与坏法 7；「待裁决」写明自定阈值来源。

## DSH 十项（只列相关项）

一手锚：master `da0d9842537f`，`open(id,'read')` + `handle.read`、`open(id,'write')` 单写者 + 冷恢复闭合（note `2026-08-27-handle-based-session-persistence`）。

| 项 | 结论 | 说明 |
|---|---|---|
| 形状 | aligned | 只读回放 = 读句柄语义；续聊 = 写句柄认领后恢复 live 流 |
| 语义 | aligned | resume 成功后重新以 idle 路径连接，不特化 |
| 不变量（append-only） | aligned | 壳不写日志；resume 由宿主负责 |
| 失败与降级 | aligned | 失败码来自宿主 `_FAILURE_TABLE`，壳按 code 呈现 |
| 信任与授权 | aligned | Bearer 复用既有端点；壳不读环境变量 |
| 回放与确定性 | aligned | 回放仍由 durable 事实重建 |
| 响应式/对比度/焦点 | 无对照 | DSH Web UI 无公开一手文本；按 PRD §4.1 与 WCAG 定值 |

## 结论

- 契约两轮后按第二轮的机械项收敛；**可进入 apply**。
- 未对齐项：无；simplified（无待决琥珀态、无拖宽/索引轨）与 deferred（子会话缩进）已在 proposal「明确不做」记账。
