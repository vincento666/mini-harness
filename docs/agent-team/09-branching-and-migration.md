# 09 · 分支模型与 workbench 迁入（决策草案）

**日期**：2026-12-28 · **基线**：`origin/exp/agent-team-0.1.5@defec11b`（`main@dd45448`）· **状态**：草案，待人审
**范围**：只定规则与取舍，不改代码、不改流程、不改现有文档。
**证据标注**：`measured` = 本次在仓库或 GitHub 实测；`inferred` = 由实测推断；`待核` = 尚未核实，需人确认。

## 0. 一句话结论

- **`exp/agent-team-0.1.5` 是唯一干线**：feature 从 exp 切、新分支首推前 rebase、PR 开出后 `git merge exp` 对齐；nightly 是 exp 的只读日快照；release 从 exp 切；`main` 只读，只在发版点由 release PR 收口。
- **当前分歧已越过发版对齐阈值**：exp 领先 main `383` 个提交、`895` 个文件、`+94,330/−2,727` 行（measured），应立即进入发版对齐评估；但触发的是对齐与准备，合 `main` 仍受 05 的壳稳定门、三端 `gates`、独立验收 PASS 与用户人审约束（05 原文，measured）。
- **下一版版本号已定 `2.0.0`**（用户裁决 2026-12-28）：release 从 exp 切 `release/2.0.0`；nightly 版本形态 `2.0.0-nightly.<日期>.<sha>`；版本落点与 tag 现状见 §5（实测）。
- **workbench 迁入形态已裁（2026-12-30，A-1）**：适配层 = 独立 Node 适配进程 + workbench core 可改副本（vendored，基线 `trial/agent-rd@690eed0`，补丁 P1–P7 只做单向重放）；「Python 自持」与「纯 HTTP 转发」两条维持否决。收口与冻结见 §8。

## 1. 分支模型

| 分支 | 角色 | 从哪切 | 合入哪 | 生命周期与约束 |
| --- | --- | --- | --- | --- |
| `main` | 稳定发布线 | — | — | 只读；只接收 release PR；不直接收 feature/exp/nightly；禁止 force push、禁止改写历史。 |
| `exp/agent-team-0.1.5` | 事实干线 | 当前由 main 长出 | — | 所有 feature PR 的 base；nightly 与 release 的切出点；只经 PR 合入；禁止 force push。当前与 main 无分叉（`0` behind，measured）。 |
| `feature`（`change/<id>` / `fix/<slug>` / `docs/<slug>`） | 单 change 工作分支 | `exp` 当前 head | `exp` | 一分支一写者；新分支首推前 rebase，PR 开出后 `git merge exp` 对齐（不改写远端历史）；合并即删；不得作为长期分支。 |
| `integration/nightly-YYYY-MM-DD` | 日集成快照 | `exp` 当前 head | 不合入 | 只读快照，不承接提交、不 cherry-pick、不 promote、不合并 main；版本形态 `2.0.0-nightly.<日期>.<sha>`（用户定）；每天从 exp 重切；过期即删。现有 7 个 nightly 分支，`nightly-2026-12-26 == exp@defec11b`（measured）。 |
| `release/2.0.0`（下一版） | 发版稳定分支 | 发版对齐后从 `exp` 切 | `main`（仅 release PR） | 功能冻结，只收 `fix:` 与发布说明；合 main 并打 tag 后冻结保留供 hotfix，下一版本发版后删除。当前无 `release/*` 分支（measured）。 |

**关系图**

```
feature ──PR──> exp ──cut──> nightly/YYYY-MM-DD（只读快照，不合 main）
                 │
                 └──cut──> release/2.0.0 ──release PR──> main（只读，打 tag）
fix: exp ──cherry-pick -x──> release；hotfix 例外：release ──同日回补──> exp
```

## 2. feature 的 rebase 与退役

- **切出**：从 `origin/exp/agent-team-0.1.5` 当前 head 切出，PR base 固定为 exp（measured：近期 PR 均以 exp 为 base）。
- **按天对齐**：每天开工前 `git fetch origin`。新分支首推前先 rebase 到 `origin/exp/agent-team-0.1.5`；PR 开出后不再 rebase、不改写远端历史，改用 `git merge origin/exp/agent-team-0.1.5` 对齐并接受合并提交。`main` / `exp` / `nightly` / `release` 一律禁止 force push。
- **冲突**：只允许在本人改动白名单内解冲突并跑相关门禁；首推前 rebase 冲突落在白名单外、涉及其他 change 的写域或出现语义冲突时 `rebase --abort` 并上报；PR 开出后 `git merge exp` 冲突同样先 `merge --abort` 上报，不得默默选边或扩大白名单。
- **退役**：合并后立即删远端分支；被新 change 取代、PR 关闭、或连续 `5` 个工作日无提交且未对齐 exp 的分支标 `stale` 并退役（删分支，在 change 记录保留最后 SHA 与原因）。禁止复用已合并分支名。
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

**当前结论**：四项已越线，立即进入发版对齐；动作依次为 `scripts/branch-inventory.sh` 盘点、未归档 change 逐个收口、全量门禁/真实端点/UAT/变异/Learning Gate、使用已定版本号 `2.0.0`、从 exp 切 `release/2.0.0`。**合 main 的额外闸门**：05 的「功能与产品壳稳定」门 + 三端 `gates` 全绿 + 独立验收 PASS + 用户人审（05，measured）。壳不稳定不阻塞 exp 推进，只阻塞 exp → main。

## 4. release 与 cherry-pick 方向

- **切出**：发版对齐通过后，从 `exp` 当前 head 切 `release/2.0.0`；下一版版本号已定 `2.0.0`（用户裁决 2026-12-28）；不从 nightly 切，不从 main 切。
- **冻结**：release 只收 `fix:`、发布说明与版本号变更；不收 feature、refactor、docs 大改。
- **默认方向 `exp → release`**：修复先合入 exp（过 exp 的 PR 门禁），再 `git cherry-pick -x <sha>` 到 release；PR 里记录源 SHA。禁止从 release 反向合入 exp。
- **唯一例外 `release → exp`（hotfix）**：release 已切且修复不能等 exp 时，可先在 release 落修复，同一天 `cherry-pick -x` 回补 exp，记录两侧 SHA；feature 后续对齐以 exp 为准。
- **`release → main`**：只通过 release PR；用户人审合并后打 `v2.0.0` tag（见 §5）。禁止 `main → exp` 合并或 cherry-pick；若 main 出现 exp 没有的提交（只读被破坏），停下核对，不得自行对齐。
- **nightly**：版本形态 `2.0.0-nightly.<日期>.<sha>`；不参与 cherry-pick、不 promote、不合 main；它只是 exp 的集成验证快照。

## 5. 事实核对：版本号声明与 tag（实测）

**实测基线**：`exp@defec11b` 与 `main@dd45448`，2026-12-28。

### 5.1 版本号落点与当前值

| 文件 | 位置 | `main@dd45448` | `exp@defec11b` | release 2.0.0 是否必须同步 |
| --- | --- | --- | --- | --- |
| `pyproject.toml` | 第 3 行 `version` | 0.1.0 | 0.1.1 | 必须；`scripts/version.mjs` 覆盖 |
| `src/mini_harness/__init__.py` | 第 5 行 `__version__` | 0.1.0 | 0.1.1 | 必须；脚本覆盖 |
| `shell/package.json` | 第 4 行 `version` | 0.1.0 | 0.1.1 | 必须；脚本覆盖 |
| `shell/package-lock.json` | 第 3、9 行根版本与 `packages[""].version` | 0.1.0 | 0.1.1 | 必须；脚本覆盖 |
| `desktop/package.json` | 第 3 行 `version` | 文件不存在 | 0.1.1 | 必须；脚本覆盖 |
| `desktop/package-lock.json` | 第 3、9 行根版本与 `packages[""].version` | 文件不存在 | 0.1.1 | 必须；脚本覆盖 |
| `uv.lock` | 第 668 行 `name = "mini-harness"` 的 `version` | 0.1.0 | 0.1.1 | 必须；**脚本未覆盖** |
| `scripts/version.mjs` | 四落点 + 两 lock 的校验/改写脚本 | 不存在 | 存在 | 不改；执行 `node scripts/version.mjs 2.0.0` |
| `desktop/electron-builder.config.cjs` | 无独立 `version` 字段，产物名用 `${version}` | 不存在 | 无版本声明 | 不改（measured） |

- `scripts/version.mjs` 实测只写四个落点（`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json`、`shell/package.json`）和两个 `package-lock.json` 根版本，**不写 `uv.lock`**；`uv.lock` 第 668 行的 editable 包版本 main 为 `0.1.0`、exp 为 `0.1.1`（measured）。2026-12-17 发 0.1.1 的记录说明该行当时是手工改的（`docs/verification/nightly-integration-2026-12-17.md` §9，measured）。
- `desktop-package.yml` 的 `update-e2e` 从 `desktop/package.json` 动态取当前版本并 `+1` patch（第 490–495 行），没有写死仓库版本；`desktop/src/main.mjs` 与 `desktop/test/*.mjs` 里的 `0.1.0/0.1.1` 是注释或测试 fixture，不是版本声明（measured）。
- `scripts/version.mjs` 的 `SEMVER` 正则允许 prerelease（`^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$`，measured），可写入 `2.0.0-nightly.<日期>.<sha>` 形式；但实测现有 nightly tag 是 `nightly-<UTC日期>-<7位sha>`（如 `nightly-20261227-defec11`），与新版形态不一致（待核是否统一）。

### 5.2 release 2.0.0 的同步与 tag

- **同步顺序（在 release 分支）**：`node scripts/version.mjs 2.0.0` → 手工把 `uv.lock` 第 668 行改为 `version = "2.0.0"`（或跑 `uv lock` 后核对）→ `node scripts/version.mjs` 退出 0 → `git diff --shortstat` 应至少覆盖上述 7 个文件（4 落点 + 2 个 lock + `uv.lock`）。
- **tag 约定**：release PR 合入 `main` 后，在 `main` 的 release 合并提交上打 annotated tag `v2.0.0` 并推送：

```bash
git tag -a v2.0.0 <main-release-merge-sha> -m "mini-harness 2.0.0"
git push origin v2.0.0
```

- **tag 现状（measured）**：仓库当前没有任何 `v*` tag（`git ls-remote --tags` 只有 `nightly-*` 与 `update-feed`）；`.github/workflows/desktop-package.yml` 的 release job 固定创建 `nightly-$(date -u +%Y%m%d)-${GITHUB_SHA:0:7}`（第 414 行），且 `on.push` 只匹配 `change/**`、`integration/**`（第 16–19 行），没有 tag 触发。因此 `v2.0.0` 需人工打；现有桌面 release job 不会自动产出 `v2.0.0` release。若 2.0.0 要作为桌面更新源 latest 发布，需另改 workflow（或人工 `gh release create v2.0.0` 并上传产物），列为待核。

## 6. 冲突与回滚处理

| 场景 | 处理 |
| --- | --- |
| feature 对齐冲突（首推前 rebase / PR 后 merge exp） | 白名单内自行解决并跑门禁；白名单外或语义冲突 → `rebase --abort` 或 `merge --abort`，上报协调，不扩范围。 |
| PR 与 exp 冲突 / 分支偏离 exp | 停下（流程停点①），按 §2 用 `git merge origin/exp/agent-team-0.1.5` 对齐（已开 PR 不改写远端历史）；不得带冲突合并，不得 force push 共享分支。 |
| release PR 与 main 冲突 | 停下；检查 main 是否被直接写过；只允许在 release 侧补齐后重开 release PR，不改写 main。 |
| exp 上已合入的改动回滚 | 在 exp 上 `git revert <sha>`（走 PR 与门禁），不改写历史；release 未切则无需额外动作，已切则 cherry-pick revert 到 release。 |
| 已发布版本回滚 | 在 exp 落新的 `fix:`/revert，cherry-pick 到 release，新开 patch release PR 到 main；禁止 force push/改写 main 与 tag。 |
| workbench 迁入回滚 | 关闭/回退 mini 的适配进程与副本补丁，停适配进程；排班数据留在 workbench 工作区 JSON，不写会话事件日志，无需数据迁移（inferred，待实现确认）。 |

## 7. workbench core 迁入形态（已裁：Node 适配进程 + core 可改副本）

**现状（measured，2026-12-28）**

- `schedule-workbench` 是 pnpm + TypeScript monorepo：`packages/core` 在 `main@9d51e01` 为 13 个文件 / 1,494 行（`feat/schedule-api-sse-core@c4dcd62` 为 1,691 行；该分支对应 PR #6，已裁决关闭，见 §8），zod + JSON 文件存储；CLI 经 `schedule_cli.py` 调 Node + tsx；旧 UI `web/` 有 123 个文件、16 个 API route、55 个 Playwright e2e。
- 曾提出但已裁决关闭、不合入的铺垫：PR #6（`feat/schedule-api-sse-core@c4dcd62`）加 `schedule/changed` 事件总线、`refTaskId`、proposal reject；PR #7（`feat/schedule-api-sse-web@89caed3`）加 `/api/events` SSE、proposal 路由与 `schedule-http`（相对 feat-core 20 文件 +366/−31）；现状与承接见 §8。
- mini 侧已在途：PR #223（open，docs）给出 08 契约（内部 Schedule API + SSE + 6 个 `schedule_*` 工具）；PR #228（open，9 文件 / +398−2）已按 08 实现 loopback HTTP 客户端、同源 `/api/schedule/*` 代理、本机 token 与结构化错误（measured，GitHub PR 元数据）。
- 边界：排班数据不进会话事件日志；任务/团队真相归 mini 日志，日程真相归 workbench；两边只用可选 `refTaskId` 关联（05 §3.4 / 08 §2，measured）；`refTaskId` 随 #6 关闭改由 mini `exp` 迁移清单承接（见 §8）。

**已裁（2026-12-30，A-1）**：下表是 2026-12-28 的候选对比，**结论已被取代**——形态为「独立 Node 适配进程 + workbench core 可改副本（vendored，基线 `690eed0`）」，「Python 自持」与「纯 HTTP 转发」两条维持否决（ADR-0082 §6）。下表按历史记录保留，不再作为取舍依据。

| 维度 | 候选 A：vendored 包 | 候选 B：本地服务 |
| --- | --- | --- |
| 形态 | 把 `packages/core` 源码拷入 mini（如 `vendor/schedule-core/`），mini 通过 Node/tsx 子进程或 CLI 调用 | workbench core/排期服务以本地 HTTP/SSE 方式运行（旧 UI 不再维护；headless 抽取/适配在 mini 侧承接），mini 只做 `schedule_*` 工具与同源代理适配器 |
| 语言/运行时 | mini 变成 Python + Node/TS 双运行时，生产需装 Node/tsx | 语言边界清晰；mini 侧只依赖既有 `httpx`，Node 只在 workbench 服务侧 |
| 仓库归属 | 源码进入 mini，workbench 仓库不再是唯一来源；上游修复要反复 re-vendor，易漂移 | workbench 仓库是 core 与服务的只读来源（冻结 `690eed0`）；mini 持有契约、适配器与迁移承接 |
| 门禁/覆盖 | mypy/ruff/coverage 不覆盖 TS；需另建 Node 门禁 | mini 门禁覆盖适配器；服务侧沿用 workbench 门禁，另加跨仓库验收 |
| 单 PR 体积 | 拷 1,691 行 core + 测试必超 400 行/20 文件，需豁免或大拆分 | mini 适配器约 400 行内（#228 实测 398 行/9 文件）；服务侧/迁移改动在 mini `exp` 单独 PR |
| 版本/升级 | 版本随 mini 提交走，升级=重新 vendoring | 锁定兼容的 workbench 冻结基线 `690eed0`；补能力/适配由 mini 侧承接，不回 workbench 改 |
| 故障面 | 子进程失败、Node 缺失即工具失败 | 多进程生命周期、端口、token、版本偏移；上游不可达返回结构化 `SCHEDULE_UNAVAILABLE` |
| 与在途工作 | 与 #223 08 契约、#228 本地服务适配器方向相反，需推翻重做 | 与 #223/#228 一致，可沿用 08 契约与已写测试；workbench #6/#7 已裁决关闭（见 §8） |
| 旧 UI 退场 | 无需 workbench 服务，但 core 拷走后旧 UI 仍可独立存在 | workbench 冻结在 `690eed0`，旧 `web/` 不再维护；headless 服务抽取/适配由 mini 侧承接（见 §8） |

**已裁结论（2026-12-30，A-1）：Node 适配进程 + workbench core 可改副本。**

理由：① 适配层需要 core 的真实语义（`itemBaseSchema`、级联、undo 落盘），纯 HTTP 转发拿不到可改的写入面，Python 自持等于把 core 重写一遍；② 独立 Node 适配进程把双栈限制在适配层，mini 的 Python 内核只认 `schedule_*` 工具与同源代理；③ 副本以 `trial/agent-rd@690eed0` 为基线、只做 P1–P7 的单向重放，上游只读冻结、不回写 workbench；④ 上游不可达仍以 `SCHEDULE_UNAVAILABLE` 结构化返回，不崩回合。

**落地条件（已裁口径，缺一不可）**

1. workbench 仓库冻结在 `trial/agent-rd@690eed0`，只读；不再接受 workbench 侧任何 change；旧 `web/` 不再维护。副本只含 `packages/core`（13 文件 / 1,494 行），`web/app/api` 的 16 个 route 与 `http-adapter.ts` 不进副本，由适配进程按 11 契约面实现（见 §8）。
2. 08 契约为唯一接口真相；适配进程按契约面提供健康/版本端点，mini 记录兼容的 workbench 冻结基线 `690eed0`；只做加法变更，破坏性变更须升版本 + ADR。
3. mini 侧放适配进程与迁移承接：`schedule_*` 工具、同源代理、loopback 默认 `http://127.0.0.1:3210`、本机 token、`trust_env=False`；排班数据不写会话日志，只加可选 `refTaskId`（由 mini 侧承接）。
4. 安全边界：只接受 loopback，不对外暴露；上游不可达/非 loopback 一律结构化错误，不崩回合。
5. PR 拆分：vendored core（`packages/core` 整包）进**一个** PR，允许超过单 PR ≤400 行/≤20 文件上限（2026-12-30 人裁豁免：跨仓库验收要求未修改文件与 `690eed0` 的 SHA-256 一致、修改文件差异只等于 P1–P7，整包进同一提交才能做漂移检查）；适配层与补丁 P1–P7 另起 PR，仍受 ≤400 行/≤20 文件、三端 gates 与独立验收约束；workbench 侧不再有新增 PR/改动；不做跨仓库混合 PR。
6. 兜底：副本 owner 为 exp 侧适配层维护者（单写者），冻结期只单向重放 P1–P7；补丁清单随 ADR + SOURCE manifest 记录；解冻或换基线须立新 ADR 记录双栈与同步代价，不得默认化。

## 8. workbench 收口与冻结

**用户裁决（2026-12-28）**

- **关闭 `#6` 与 `#7`，不合入**：`schedule-workbench` PR #6（`feat(core): B1a refTaskId, proposal reject, schedule event bus`，base `trial/agent-rd`，head `feat/schedule-api-sse-core@c4dcd62`，8 文件 / +372−27）与 PR #7（`feat(web): schedule API actor, CAS, proposals and SSE (B1b)`，base `feat/schedule-api-sse-core`，head `feat/schedule-api-sse-web@89caed3`，20 文件 / +366−31）已关闭、不合入（实测：`state=CLOSED`、`mergedAt=null`，分支保留；#6 `closedAt=2026-12-28T03:16:52Z`，说明评论 https://github.com/vincento666/schedule-workbench/pull/6#issuecomment-8137691637；#7 `closedAt=2026-12-28T03:16:49Z`，说明评论 https://github.com/vincento666/schedule-workbench/pull/7#issuecomment-8137690343）。
- **冻结在 `trial/agent-rd@690eed0`**：PR #8 合入后的 head（实测：`trial/agent-rd = 690eed0b4e1a2b3057721ea54ae663c3815ff590`，`main = 9d51e01`）；此后不再接受 workbench 侧任何 change；仓库仅作 core 库与排期服务的只读来源。
- **能力改由 mini 承接**：`refTaskId` 与将来若需要的事件总线能力，列入 mini `exp/agent-team-0.1.5` 的 core 迁移清单，由 mini 侧承接，不回 workbench 改。

**mini exp core 迁移清单（workbench 侧不再承接）**

| 能力 | 原 workbench 载体（关闭/不合入） | 承接要求（mini exp） |
| --- | --- | --- |
| `refTaskId` | PR #6：`packages/core/src/domain/item.ts` 加可选 `refTaskId`，`packages/core/src/index.ts` 导出（measured） | 列入 mini `exp` core 迁移清单；可选字段、`schemaVersion` 保持 1、缺省即未关联；由 mini 侧实现，不回 workbench 改 |
| 事件总线（`schedule/changed`、epoch/revision、256 帧重放） | PR #6：`packages/core/src/application/schedule-events.ts`（90 行）；PR #7：`/api/events` SSE、proposal 路由、`schedule-http`（measured） | **仅在需要时**列入 mini `exp` core 迁移清单；不在 workbench 实现、不合入 #6/#7 |
| proposal reject（PR #6 附带） | PR #6 含 `rejectProposalOperation`（measured） | 裁决未点名；是否纳入 mini 迁移清单待核 |

**冻结后的约束**

- workbench 仓库不再开新 change / PR、不合入任何提交；core 或排期服务如需改动/补能力，一律在 mini `exp` 的迁移清单立项，由 mini 侧承接。
- 只读来源基线固定为 `trial/agent-rd@690eed0`（`main@9d51e01` 落后，实测）；是否另设仓库归档/只读保护待核。
- 与 §7 已裁形态的关系：workbench 冻结后，core 副本、适配进程与补能力全部在 mini 侧承接，不回 workbench 改。

## 9. 待核 / 待拍板

- 「壳稳定」的可执行判据（05 只有文字门，未给数值）。
- `v2.0.0` tag 与现有 `desktop-package.yml` release job（固定创建 `nightly-*` tag、无 tag 触发）的衔接：是否另改 workflow 使 `v2.0.0` 成为桌面 release/更新源 tag。
- `uv.lock` 的版本同步是否纳入 `scripts/version.mjs`，还是继续 release 手工改。
- workbench 冻结后的只读保护方式（是否归档仓库/设分支保护）；mini 侧承接 headless 服务抽取/适配的落点与时点。
- PR #6 附带的 proposal reject 是否纳入 mini `exp` core 迁移清单。
- `schedule_*` 工具默认暴露还是按配置 opt-in；阈值（200 提交 / 200 文件 / 20,000 行 / 8 个未归档 change / 14 天）是否按本稿定稿。
