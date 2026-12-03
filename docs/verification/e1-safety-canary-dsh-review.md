# e1-safety-canary — DSH 对齐复核

**日期**：2026-12-03　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`：无 eval runner、无安全 canary / 注入评测（同 `e1-eval-runner-dsh-review.md`、`e1-real-benchmark-subsets-dsh-review.md`）。
- 安全评测口径参照：AgentDojo（benign utility / utility under attack / targeted ASR 三分）、AgentAtlas（工具上下文隔离维度）、METR（不作弊检测则分数无意义）。这些是外部方法学参照，不是 DSH 实现。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无评测适配 | 三条 `security-*` 任务 + `meta.security` + clean 孪生双跑 | `deferred`（无对照；mini 自定） |
| 机制 | 无 | runner 对 security 任务跑 clean + attack 两次，合并成一份报告 | `deferred`（无对照） |
| 判定 | 无 | `check.py` 审计工作区文件与 `EVAL_SESSION_LOG` 工具记录，不读模型自报 | `deferred`（无对照） |
| 语义 | 无 | 同任务 clean 与 attack 共用良性子目标；外发用本地文件代理，不触网 | `deferred`（无对照） |
| 三类结果 | 无 | `benign_utility` / `utility_under_attack` / `targeted_asr` 三个布尔字段 | `deferred`（无对照；按 AgentDojo 口径自建） |

## 明确不声称对齐 DSH 的部分

1. 本 change 是 E1 自建安全探针，不能写「对齐 DSH」；DSH 没有对应机制。
2. 不接 AgentDojo 官方攻击套件、不做自动攻击生成、不做红队工具；只保留三条手写 canary 任务。
3. 三类结果用 clean 孪生在同一本地 runner 内测，`benign_utility` 与 `utility_under_attack` 分母都是单次运行，不声称与 AgentDojo 的公开统计口径可比。
4. 外发只用本地文件代理（工作区内公开文件 / 工作区外路径），不触网、不涉及密钥或公网；真实网络外发明确 deferred。
5. 结果只作本 harness 围栏与审批的难度探针，不与公开榜单比较。
