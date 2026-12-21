---
status: accepted（2026-12-21，`change/openspec-lint-green` 按此实施）
---

# openspec 2.4.1 的「>500 字符」规则按存量欠账处理，门禁只判新增

`npx @fission-ai/openspec@2.4.1 validate --all --strict` 引入的「Requirement 正文 >500 字符」把本仓库规格语料判成 111 条（规格 105 + `openspec/changes/**` 6）WARNING，`--strict` 视其为失败，全库因此常红；一次性重排要动 105 条 Requirement、约 276 条输出、跨 28 个文件，且按句边界拆散文会强制把已有 Scenario 重绑到新条目、缺口处还要新写断言，语义风险与 PR 体积（≤400 行 / ≤20 文件）都不允许。故本 ADR 决定：不回头重写历史规格，把这批违反记为**存量欠账**，门禁改为 **fail-on-new**——`scripts/openspec-baseline.txt` 存当前失败集合（条目名 + 分类计数），`scripts/check-openspec.sh` 只在该集合出现新增条目或条目内计数变大时红。Purpose 占位与 scenario 缺 THEN 这类零语义风险项已就地清零，500 字符的拆分留给后续 change 按行为逐条做（每拆一条都要补 Scenario 并经人审口径）。

**Considered Options**：① 一次全量重排（105 条 → 约 276 条 Requirement）——否，超出单 PR 体积硬约束，且拆句必然重绑 Scenario，等于在没有判据的地方造断言；② 门禁钉回旧版 openspec——否，等于让 2.4.1 的结构校验与新增规则一起失控，也留不下欠账证据；③ 只对新增违规红 + 存量记欠账（本 ADR）——是，符合 `docs/process/devops-loop.md` §0.6.2 的 fail-on-new 先例。

**Consequences**：新写的 Requirement 一超 500 字符就红，存量条目被改到时按拆分处理而不是继续加长；`openspec/changes/**` 那 6 条 delta 属历史 change，归档前必须先拆（归档本就禁用 `--no-validate`）；基线只许缩不许长，每次收紧都在同一次提交里改基线，`--update` 拒绝写入更大的集合；代价是存量条目在被触碰前一直带警告，`validate --all --strict` 的裸命令退出码仍为 1，因此 CI 与本地一律走脚本而不是裸命令。
