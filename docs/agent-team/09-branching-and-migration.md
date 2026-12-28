# 09 · 分支模型与 workbench 迁入（决策草案）

**日期**：2026-12-28 · **基线**：`origin/exp/agent-team-0.1.5@defec11b`（`main@dd45448`）· **状态**：草案，待人审
**范围**：只定规则与取舍，不改代码、不改流程、不改现有文档。
**证据标注**：`measured` = 本次在仓库或 GitHub 实测；`inferred` = 由实测推断；`待核` = 尚未核实，需人确认。

## 0. 一句话结论

- **`exp/agent-team-0.1.5` 是唯一干线**：feature 从 exp 切、按天 rebase、PR 回 exp；nightly 是 exp 的只读日快照；release 从 exp 切；`main` 只读，只在发版点由 release PR 收口。
- **当前分歧已越过发版对齐阈值**：exp 领先 main `383` 个提交、`895` 个文件、`+94,330/−2,727` 行（measured），应立即进入发版对齐评估；但触发的是对齐与准备，合 `main` 仍受 05 的壳稳定门、三端 `gates`、独立验收 PASS 与用户人审约束（05 原文，measured）。
- **workbench 迁入选「本地服务」**：workbench 仓库只保留 `packages/core` 与无旧 UI 的本地服务，mini 的 exp 只放适配器；不选 vendored 包。

## 1. 分支模型

| 分支 | 角色 | 从哪切 | 合入哪 | 生命周期与约束 |
| --- | --- | --- | --- | --- |
| `main` | 稳定发布线 | — | — | 只读；只接收 release PR；不直接收 feature/exp/nightly；禁止 force push、禁止改写历史。 |
| `exp/agent-team-0.1.5` | 事实干线 | 当前由 main 长出 | — | 所有 feature PR 的 base；nightly 与 release 的切出点；只经 PR 合入；禁止 force push。当前与 main 无分叉（`0` behind，measured）。 |
| `feature`（`change/<id>` / `fix/<slug>` / `docs/<slug>`） | 单 change 工作分支 | `exp` 当前 head | `exp` | 一分支一写者；按天 rebase；合并即删；不得作为长期分支。 |
| `integration/nightly-YYYY-MM-DD` | 日集成快照 | `exp` 当前 head | 不合入 | 只读快照，不承接提交、不 cherry-pick、不 promote、不合并 main；每天从 exp 重切；过期即删。现有 7 个 nightly 分支，`nightly-2026-12-26 == exp@defec11b`（measured）。 |
| `release/<version>` | 发版稳定分支 | 发版对齐后从 `exp` 切 | `main`（仅 release PR） | 功能冻结，只收 `fix:` 与发布说明；合 main 并打 tag 后冻结保留供 hotfix，下一版本发版后删除。当前无 `release/*` 分支（measured）。 |

**关系图**

```
feature ──PR──> exp ──cut──> nightly/YYYY-MM-DD（只读快照，不合 main）
                 │
                 └──cut──> release/x.y.z ──release PR──> main（只读，打 tag）
fix: exp ──cherry-pick -x──> release；hotfix 例外：release ──同日回补──> exp
```

## 2. feature 的 rebase 与退役

- **切出**：从 `origin/exp/agent-team-0.1.5` 当前 head 切出，PR base 固定为 exp（measured：近期 PR 均以 exp 为 base）。
- **按天 rebase**：每天开工前执行 `git fetch origin && git rebase origin/exp/agent-team-0.1.5`；rebase 后只对**本人 feature 分支**使用 `git push --force-with-lease`。`main` / `exp` / `nightly` / `release` 一律禁止 force push（`inferred`：按天 rebase 必须改写 feature 历史；与团队规则「agent 不 force push」的例外需人确认，待核）。
- **冲突**：只允许在本人改动白名单内解冲突并跑相关门禁；冲突落在白名单外、涉及其他 change 的写域、或出现语义冲突时，`rebase --abort` 并上报，不得默默选边或扩大白名单。
- **退役**：合并后立即删远端分支；被新 change 取代、PR 关闭、或连续 `5` 个工作日无提交且未 rebase 的分支标 `stale` 并退役（删分支，在 change 记录保留最后 SHA 与原因）。禁止复用已合并分支名。
- **并行上限**：沿用每项目 WIP 上限 `2`（`1` 个写任务 + `1` 个读/调研任务）（团队规范，待核是否对 mini 单项目单列）。

## 3. 分歧到多大触发发版对齐

触发的是**发版对齐评审与 release 准备**，不是自动合 main。任一条件成立即触发：

| 触发项 | 阈值（建议） | 当前实测（2026-12-28） | 结论 |
| --- | --- | --- | --- |
| exp 领先 main 提交数 | ≥ 200 | 383 | **已触发**（measured） |
| 变更文件数（`main...exp`） | ≥ 200 | 895 | **已触发**（measured） |
| 变更行数（`main...exp`） | ≥ 20,000 | +94,330 / −2,727 | **已触发**（measured） |
| 未归档 change 数 | ≥ 8 | 18（不含 `archive/`） | **已触发**（measured） |
| 距上次 main 提交 | ≥ 14 天 | 12 天（main 最后提交 2026-12-16） | 未触发，临近（measured） |
| 协议/durable 事件/数据格式不兼容，或安全修复 | 任意 | 当前 `protocol` 1（待核后续） | 出现即触发（inferred） |
| 用户指定发版点 | 任意 | — | 立即触发 |

**当前结论**：四项已越线，立即进入发版对齐；动作依次为 `scripts/branch-inventory.sh` 盘点、未归档 change 逐个收口、全量门禁/真实端点/UAT/变异/Learning Gate、确定版本号、从 exp 切 `release/<version>`。**合 main 的额外闸门**：05 的「功能与产品壳稳定」门 + 三端 `gates` 全绿 + 独立验收 PASS + 用户人审（05，measured）。壳不稳定不阻塞 exp 推进，只阻塞 exp → main。

## 4. release 与 cherry-pick 方向

- **切出**：发版对齐通过后，从 `exp` 当前 head 切 `release/<version>`；版本号由发版对齐时人定（待核）；不从 nightly 切，不从 main 切。
- **冻结**：release 只收 `fix:`、发布说明与版本号变更；不收 feature、refactor、docs 大改。
- **默认方向 `exp → release`**：修复先合入 exp（过 exp 的 PR 门禁），再 `git cherry-pick -x <sha>` 到 release；PR 里记录源 SHA。禁止从 release 反向合入 exp。
- **唯一例外 `release → exp`（hotfix）**：release 已切且修复不能等 exp 时，可先在 release 落修复，同一天 `cherry-pick -x` 回补 exp，记录两侧 SHA；次日按天 rebase 的 feature 以 exp 为准。
- **`release → main`**：只通过 release PR；用户人审合并后打 `v<version>` tag。禁止 `main → exp` 合并或 cherry-pick；若 main 出现 exp 没有的提交（只读被破坏），停下核对，不得自行对齐。
- **nightly**：不参与 cherry-pick、不 promote、不合 main；它只是 exp 的集成验证快照。

## 5. 冲突与回滚处理

| 场景 | 处理 |
| --- | --- |
| feature rebase 冲突 | 白名单内自行解决并跑门禁；白名单外或语义冲突 → `rebase --abort`，上报协调，不扩范围。 |
| PR 与 exp 冲突 / 分支偏离 exp | 停下（流程停点①），先 rebase 再推；不得带冲突合并，不得 force push 共享分支。 |
| release PR 与 main 冲突 | 停下；检查 main 是否被直接写过；只允许在 release 侧补齐后重开 release PR，不改写 main。 |
| exp 上已合入的改动回滚 | 在 exp 上 `git revert <sha>`（走 PR 与门禁），不改写历史；release 未切则无需额外动作，已切则 cherry-pick revert 到 release。 |
| 已发布版本回滚 | 在 exp 落新的 `fix:`/revert，cherry-pick 到 release，新开 patch release PR 到 main；禁止 force push/改写 main 与 tag。 |
| workbench 迁入回滚 | 关闭/回退 mini 的适配器 PR，停本地服务；排班数据留在 workbench 工作区 JSON，不写会话事件日志，无需数据迁移（inferred，待实现确认）。 |

## 6. workbench core 迁入：vendored 包 vs 本地服务

**现状（measured，2026-12-28）**

- `schedule-workbench` 是 pnpm + TypeScript monorepo：`packages/core` 在 `main@9d51e01` 为 13 个文件 / 1,494 行（`feat/schedule-api-sse-core@c4dcd62` 为 1,691 行），zod + JSON 文件存储；CLI 经 `schedule_cli.py` 调 Node + tsx；旧 UI `web/` 有 123 个文件、16 个 API route、55 个 Playwright e2e。
- 已存在的服务化铺垫：`feat/schedule-api-sse-core` 加 `schedule/changed` 事件总线、`refTaskId`、proposal reject；`feat/schedule-api-sse-web@89caed3` 加 `/api/events` SSE、proposal 路由与 `schedule-http`（相对 feat-core 20 文件 +366/−31）。
- mini 侧已在途：PR #223（open，docs）给出 08 契约（内部 Schedule API + SSE + 6 个 `schedule_*` 工具）；PR #228（open，9 文件 / +398−2）已按 08 实现 loopback HTTP 客户端、同源 `/api/schedule/*` 代理、本机 token 与结构化错误（measured，GitHub PR 元数据）。
- 边界：排班数据不进会话事件日志；任务/团队真相归 mini 日志，日程真相归 workbench；两边只用可选 `refTaskId` 关联（05 §3.4 / 08 §2，measured）。

| 维度 | 候选 A：vendored 包 | 候选 B：本地服务 |
| --- | --- | --- |
| 形态 | 把 `packages/core` 源码拷入 mini（如 `vendor/schedule-core/`），mini 通过 Node/tsx 子进程或 CLI 调用 | workbench core 以无旧 UI 的本地 HTTP/SSE 服务运行，mini 只做 `schedule_*` 工具与同源代理适配器 |
| 语言/运行时 | mini 变成 Python + Node/TS 双运行时，生产需装 Node/tsx | 语言边界清晰；mini 侧只依赖既有 `httpx`，Node 只在 workbench 服务侧 |
| 仓库归属 | 源码进入 mini，workbench 仓库不再是唯一来源；上游修复要反复 re-vendor，易漂移 | workbench 仓库仍是 core 与服务的唯一来源；mini 只持有契约与适配器 |
| 门禁/覆盖 | mypy/ruff/coverage 不覆盖 TS；需另建 Node 门禁 | mini 门禁覆盖适配器；服务侧沿用 workbench 门禁，另加跨仓库验收 |
| 单 PR 体积 | 拷 1,691 行 core + 测试必超 400 行/20 文件，需豁免或大拆分 | mini 适配器约 400 行内（#228 实测 398 行/9 文件）；服务侧改动在 workbench 仓库单独成 PR |
| 版本/升级 | 版本随 mini 提交走，升级=重新 vendoring | 需契约版本/健康检查与兼容 workbench commit；升级独立，可灰度 |
| 故障面 | 子进程失败、Node 缺失即工具失败 | 多进程生命周期、端口、token、版本偏移；上游不可达返回结构化 `SCHEDULE_UNAVAILABLE` |
| 与在途工作 | 与 #223 08 契约、#228 本地服务适配器方向相反，需推翻重做 | 与 #223/#228 一致，可沿用 08 契约与已写测试 |
| 旧 UI 退场 | 无需 workbench 服务，但 core 拷走后旧 UI 仍可独立存在 | 需把 core 从 Next 旧 UI 中抽成 headless 服务；旧 `web/` 冻结/归档，不再维护 |

**取舍建议：选 B 本地服务。**

理由：① 保持 mini Python 核心不被 Node/TS 双栈污染，符合「技术栈切换不留旧栈痕迹」；② workbench 仓库正好收敛为「core 库 + 排期服务」来源，旧 UI 冻结而不必把 UI 依赖一起搬进 mini；③ #223 的 08 契约与 #228 的适配器已按此方向在途，改选 A 会作废在途实现并触发大体积 PR 豁免；④ 服务可独立升级/回滚，故障以 `SCHEDULE_UNAVAILABLE` 结构化返回，不崩回合。

**B 的落地条件（缺一不可）**

1. workbench 仓库只维护 `packages/core` + 无 Next 旧 UI 的 headless 服务入口；旧 `web/` 冻结、不再加功能（待核：抽离负责人/时点）。
2. 08 契约为唯一接口真相；服务提供健康/版本端点，mini 记录兼容的 workbench commit SHA；只做加法变更，破坏性变更须升版本 + ADR。
3. mini 的 exp 只放适配器：`schedule_*` 工具、同源代理、loopback 默认 `http://127.0.0.1:3210`、本机 token、`trust_env=False`；排班数据不写会话日志，只加可选 `refTaskId`。
4. 安全边界：只接受 loopback，不对外暴露；上游不可达/非 loopback 一律结构化错误，不崩回合。
5. PR 拆分：workbench 服务改动在 workbench 仓库单独 PR，mini 适配器在 mini exp 单独 PR；两仓库各自 ≤400 行/≤20 文件、三端 gates、独立验收；不做跨仓库混合 PR。
6. 兜底：若发版对齐前 workbench 无法交付 headless 服务，可临时降级为 vendored 包，但须立 ADR 记录双栈与同步代价，不得默认化（待核）。

**待核 / 待拍板**

- 下一个版本号与 `release/<version>` 名称；「壳稳定」的可执行判据（05 只有文字门，未给数值）。
- feature 分支按天 rebase 的 `--force-with-lease` 是否作为「agent 不 force push」的明确例外。
- workbench 旧 `web/` 的冻结/归档方式与分支保护；headless 服务由谁在哪个仓库交付。
- `schedule_*` 工具默认暴露还是按配置 opt-in；阈值（200 提交 / 200 文件 / 20,000 行 / 8 个未归档 change / 14 天）是否按本稿定稿。
