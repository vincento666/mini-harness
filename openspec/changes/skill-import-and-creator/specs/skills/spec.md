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

### Requirement: 打包元数据可选

`_meta.json` SHALL 是可选文件：缺失时导入照常通过；存在时 SHALL 是 JSON 对象且含非空 `id` 与非空语义化 `version`，否则导入被拒绝。

#### Scenario: 没有 _meta.json 的合法技能

- **WHEN** 包里只有 `SKILL.md` 与普通文件，没有 `_meta.json`
- **THEN** 导入成功

#### Scenario: 坏的 _meta.json

- **WHEN** `_meta.json` 的 `version` 是 `v1`
- **THEN** 导入被拒绝，提示改成 `1.0.0` 这种语义化版本

### Requirement: 内置 skill-creator 的交付物

内置 `skill-creator` 的打包脚本 SHALL 输出 `<name>.zip`，归档根 SHALL 是技能目录且目录名等于 frontmatter `name`。创作脚本 MUST NOT 依赖不存在的工具生成技能 id，缺省 SHALL 本地生成 `<YYYYMMDD>-<6 位十六进制>`。校验脚本 SHALL 与导入共用同一套规则。

#### Scenario: 打包产物可直接导入

- **WHEN** 用 `init_skill.py` 创建技能、`package_skill.py` 打包，再把产物导入
- **THEN** 产物是 `.zip`，导入返回 201，且落位目录名等于 `name`

#### Scenario: 没有 generate_skill_id 也能创建

- **WHEN** 不传 `--id` 运行 `init_skill.py`
- **THEN** 命令成功，`_meta.json` 的 `id` 形如 `20261218-a1b2c3`

#### Scenario: 校验器不再误拒

- **WHEN** 一个只有 `SKILL.md`、无 `_meta.json`、带 `disable-model-invocation` 的技能跑校验
- **THEN** 校验通过
