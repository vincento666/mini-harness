---
status: proposed
---

# openspec 门禁只判「本 change 全绿 + 无新增红」，存量红记为欠账

`openspec validate --all --strict`（2.4.1）在 `exp/agent-team-0.1.5@3673af1` 实测 **23 passed / 30 failed（53 items）**、退出码 1：30 个失败项（主规格 27 / 35、未归档 change 3 / 18）共 **128 条 WARNING、0 条 ERROR**——114 条「Requirement 正文 >500 字符」、13 条「Purpose 仍是占位」、1 条「Scenario 缺 THEN」，全部被 `--strict` 视为失败。`AGENTS.md` 与 `docs/agent-team/04-phase4-exit-criteria.md` 把「全库全绿」写进每个 change 的归档与合并条件，于是每个 change 都被 30 项历史欠账拖住，只能在验收文档里人工对比基线（如 `docs/verification/agent-team-idle-reclaim-uat.md:48`）。故本 ADR 把 **change 级**的 openspec 判定收窄为两条：① **本 change 全绿**——`openspec validate <change-id> --strict` 退出码 0（`scripts/check-change.sh:79` 已在跑的就是这条；没有 change 目录的 docs-only PR 不适用①）；② **无新增红**——以 `git merge-base <目标分支> HEAD` 的树为基线，基线与 head 各跑一次 `openspec validate --all --strict --json --no-interactive`，把每条非 INFO 的 finding 归到键 `(条目类型, 条目 id, 级别, 分类)` 并按键计数（分类取「>500 字符」「Purpose 占位」两类，其余每条消息原文各成一类），**任一键的 head 计数大于基线计数即新增红**——新出现的失败条目、往已红条目里再加一条违规、让绿条目变红，都落在这条定义里。**ERROR 级不豁免**：基线 0 条，head 出现任何 ERROR 一律红。按计数而不是按 `requirements[N]` 下标比对，是因为在已有违规的规格里插入一条干净 Requirement 会让其后所有违规的下标整体后移，按下标比对会把存量误报成新增。本 ADR 是 mini 自定的流程门禁，不改 harness 运行时行为，未做 DSH 对标。

Considered options：一次清零后维持全库全绿——否，114 条 >500 要拆成约三倍条目并重绑 Scenario，等于在没有判据的地方造断言，也超出单 PR ≤400 行的体积约束，且在那之前每个 change 继续被拖住；存量清理另立 change 按行为逐条做，不作为其它 change 的前置。钉回旧版 openspec——否，会连带失去 2.4.1 的结构校验，也留不下欠账证据。静态基线文件（未合并分支 `change/openspec-lint-green` 上的 ADR 所用的 `scripts/openspec-baseline.txt` 与只缩不涨的 `--update`）——不作默认，它是入库状态，#206 / #201 / 1a 等在途 PR 每合一个都要改同一个文件，制造冲突并在「谁先合」之间产生口径漂移；merge-base 比对不需要入库状态，每个 PR 自带基线。若该分支先合入，其脚本可作为本 ADR ②的执行器，但键的粒度以本 ADR 为准（它只覆盖 >500 一类，本 ADR 覆盖全部非 INFO 类别）。按下标精确比对——否，见上文下标漂移。维持现状——否，判据无法机器复核，且正是本 ADR 要解决的问题。

**Cost 与已知缺口**：① 等量置换——在同一已红条目里删一条存量违规、同时新增一条违规，计数不变，②放行；兜底是①（change 自己的 delta 必须严格全绿），所以置换只可能发生在归档 sync 进主规格那一步，验收时对照裸命令输出里的 `requirements[N]` 复核；② 存量欠账不再拦截，欠账总数不会自动下降，只靠「任何 change 不得新增红」保证单调不涨，必须在每次汇报里继续披露（见审计）；③ 分支落后目标分支时基线不反映目标分支的新状态，合并前须 rebase 或合并目标分支后重跑（禁 force 的现有纪律不变）。**不降低的部分**：本 ADR 只收窄 openspec 这一项在 change 级的判定；main 发布门禁的其余各项——三端 `gates`、独立验收、UAT、真实端点、变异、Learning Gate——一字不动；`docs/agent-team/04-phase4-exit-criteria.md:22` 的 **G4（门禁基线）仍要求 `--all --strict` 全库全绿**，作为里程碑出口而不是 change 准入条件保留——单个 change 靠「无新增红」通过，不等于里程碑可以带着欠账收口。**影响面（本 PR 只写 ADR，以下文本的改写留给后续 change）**：`AGENTS.md` 的归档条件、`openspec/config.yaml` 的 `archive` guidance、`docs/agent-team/01-roadmap.md:222`、`04-phase4-exit-criteria.md:64`（docs-only 那一行；:22 的 G4 不改）、团队流程规范「发布门禁」里的「`openspec validate --all --strict` 全绿」；`docs/agent-team/03-decisions-and-risks.md` 的 D4 是模型分级的硬边界，与本工作项同号不同事。实测 `3673af1` 上 openspec **没有进 CI**（`.github/workflows/`、`scripts/gates.sh`、`scripts/pre-commit.sh` 均无调用），唯一在跑的是 `scripts/check-change.sh:79` 的单 change 严格校验，②目前没有自动执行器。**后续 change（不在本 PR 白名单内）**：新增 `scripts/check-openspec.sh <change-id>`，①调既有单 change 校验，②按上文定义比对 merge-base 与 head 的 JSON，退出码即判决；接进 `scripts/check-change.sh` 与 `.github/workflows/gates.yml`（ubuntu 单端，不新增 required check 名）；同步改写上面列出的文本——改 CI 触及分支保护，须人裁决。**迁移窗口**：自本 ADR 被接受起按①②执行；关闭信号是 `exp/agent-team-0.1.5` 头部裸命令退出码回到 0（即 G4 满足），届时②与「全绿」等价，执行器保留、无额外动作；窗口不设日历截止日。**回滚**：本 ADR 是 docs-only，回滚即 revert 本 PR 的提交，无数据与格式迁移；后续 change 落地后回滚即 revert 其提交（脚本、CI）；裸命令自始至终未被修改，回滚后判定立即回到「全库全绿」。**审计方式（可复核）**：每次归档或 PR 在验证文档或 PR 正文贴三项原文——(a) `openspec validate <change-id> --strict` 的退出码；(b) 基线与 head 两次 `openspec validate --all --strict` 的 `Totals:` 行（裸命令退出码照旧为 1，不是判决信号，但读数必须披露）；(c) ②的输出：每个新增红的键与增量，或「无新增红」。复核人在 PR 头部用同一组命令重算，不依赖任何入库的基线文件：

```bash
B=$(git merge-base origin/exp/agent-team-0.1.5 HEAD)
git worktree add --detach /tmp/os-base "$B"
(cd /tmp/os-base && openspec validate --all --strict --json --no-interactive) > base.json
openspec validate --all --strict --json --no-interactive > head.json
```

比对脚本入库之前，原型与红证见本 ADR 的 PR 正文。
