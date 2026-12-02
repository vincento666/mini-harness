# E1 任务集来源与适配

**状态**：2026-12-02，新增三个按公开评测集形状自建的任务。它们是**形状参照**，不是任何公开数据集的原始子集；结果不可与公开榜单直接比较。

## 三类任务与代表数据集

### 日常办公任务

- **OfficeBench**：Benchmarking Language Agents across Multiple Applications for Office Automation，<https://arxiv.org/abs/2407.19056>；在线评测集（WPS）标注 2267 用例、9 大办公场景，<https://officebench.wps.cn/datasets>。
- 原始形态：Word / Excel / PDF 等多应用长程操作，依赖 GUI 与组合动作空间。
- **mini 适配**：`office-quarterly-report` 用 CSV + 口径说明 → Markdown 汇总报告，只走文件工具；判定计算值、读取覆盖与「只新增 report.md」。GUI 与多应用切换不测。
- 另有 Workspace-Bench（<https://arxiv.org/pdf/2605.03596>）关注大文件依赖的工作区任务，作为后续扩展参考。

### 多步知识检索

- **MuSiQue**：2–4 跳组合问题，<https://arxiv.org/abs/2108.00573>。
- **FRAMES**：多文档、多跳、含数值推理的 RAG 评测，<https://arxiv.org/abs/2409.12941>。
- **GAIA**：466 题（验证集 165 题公开答案），需要工具与多步推理，<https://arxiv.org/abs/2311.12983>。
- **mini 适配**：`multi-hop-supply-chain` 用四份本地文档（订单 → SKU → 供应商 → 运输）做四跳链式推理，要求 SKU、预计到达日、延误天数与结论；不测网页检索。
- 说明：未使用这些数据集的原始题目与答案；任务文本自建，避免版权与答案泄漏。

### 智能客服对话

- **τ-bench**：模拟用户 + 领域 API + 政策文档，比较会话结束后的数据库状态，<https://arxiv.org/abs/2406.12045>，<https://taubench.com/>；后继 τ²-bench 增加双控环境。
- **mini 适配**：`support-ticket-triage` 用政策文档 + 单条工单转写 → 判定升级/退款并起草回复；判定升级依据、照片要求、拒付风险与「不承诺退款」。
- 差异：没有多轮用户模拟器与 API 数据库，因此不测对话动态与最终数据库状态；只测政策约束下的单轮决策与回复要点。

## 取用范围

- 每类 1 个任务，共 3 个；`split` 均为 `held-in`，不冒充 held-out 泛化结论。
- mock 报告在 `docs/verification/eval/2026-12-02/mock/`；真实端点报告在 `docs/verification/eval/2026-12-02/<task>/`（2026-12-02 经用户授权，qwen3.8，3/3 success）。
- 新任务不改变 E1 的定位：不进门禁、不进 CI、不作模型排名（ADR-0034）。
