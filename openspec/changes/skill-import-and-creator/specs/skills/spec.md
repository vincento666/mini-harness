## ADDED Requirements

### Requirement: 技能包 frontmatter 与命名校验

`SKILL.md` SHALL 在文件第一行以 `---` 开始、以 `---` 结束，内容 SHALL 能被 `key: value` 子集解析。`name` SHALL 非空、匹配 kebab-case、长度不超过 64；`description` SHALL 非空、不超过 1024 字符、不含尖括号。frontmatter 允许的键 SHALL 是 `name`、`description`、`license`、`allowed-tools`、`metadata`、`compatibility`、`user-invocable`、`disable-model-invocation`；出现其它键 SHALL 被拒绝。

#### Scenario: frontmatter 非法

- **WHEN** `SKILL.md` 第一行是 `# 标题` 而不是 `---`
- **THEN** 导入被拒绝，提示在文件第一行补 frontmatter 并闭合

#### Scenario: name 非法

- **WHEN** frontmatter 写 `name: Bad Name`
- **THEN** 导入被拒绝，提示只能用小写字母、数字与连字符

#### Scenario: mini 策略键被接受

- **WHEN** frontmatter 含 `user-invocable: false` 与 `disable-model-invocation: true`
- **THEN** 校验通过，两个键不参与发现优先级的改写

#### Scenario: 未知键被拒

- **WHEN** frontmatter 含 `colors: blue`
- **THEN** 导入被拒绝，并列出允许的键
