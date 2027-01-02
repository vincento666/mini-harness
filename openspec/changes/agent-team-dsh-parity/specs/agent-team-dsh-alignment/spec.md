## ADDED Requirements

### Requirement: DSH 归属声明必须可回溯

仓库里任何声称「DSH 这么做」的说明（架构文档、ADR、change 的 DSH 段）SHALL 给出一手来源 URL 与 commit；指不到一手赋值点的条目 MUST 标为「mini 设计选择」。文档 MUST NOT 出现「只取共同内核形状」这类无来源限定的说法。

#### Scenario: 指不到一手来源的条目被标成 mini 自选

- **WHEN** 读 `docs/agent-team/02-architecture-and-boundaries.md` §12 的三形状结论表
- **THEN** 每条要么给出一手 URL 与 commit，要么明写「mini 设计选择」，没有无来源限定的表述

### Requirement: 对齐复核必须给出归档判决并落盘

对齐复核的结论 SHALL 落在 `docs/verification/agent-team-dsh-parity-review.md`，其中 SHALL 有一句关于被复核项能否归档的判决；不可归档时 SHALL 写清还差什么。

#### Scenario: 复核记录带归档判决

- **WHEN** 读 `docs/verification/agent-team-dsh-parity-review.md`
- **THEN** 文件里有一句「可否归档」的判决，且不可归档时列出了差距项

### Requirement: 真实端点未跑通时不得记 PASS

真实端点验收若缺 provider 密钥或未真正跑成会话，记录 SHALL 写 BLOCKED 与恢复路径（谁、需要什么、补跑命令），MUST NOT 写成 PASS。

#### Scenario: 缺密钥时记 BLOCKED

- **WHEN** 缺 provider 密钥时补跑真实端点验收
- **THEN** 验收记录里的判决是 BLOCKED 并附恢复路径与补跑命令，没有 PASS
