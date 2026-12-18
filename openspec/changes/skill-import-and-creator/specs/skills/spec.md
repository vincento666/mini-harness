## ADDED Requirements

### Requirement: 技能包结构校验

系统 SHALL 在导入前校验包形状：包内必须存在 `SKILL.md`。压缩包 SHALL 支持两种形态：单顶层技能目录（所有成员在同一目录下，目录名等于 frontmatter `name`），或根级 `SKILL.md`（由 `name` 自动补出同名目录，其余条目原样放进该目录）。空包、路径含绝对路径或 `..` 或空段、含符号链接、超过 200 个文件或解压后超过 4 MiB 的包 SHALL 被拒绝。

#### Scenario: 缺 SKILL.md

- **WHEN** 导入一个只有 `notes.txt` 的压缩包
- **THEN** 导入被拒绝，提示「缺少 SKILL.md」并说明应把 `SKILL.md` 放在技能目录第一层

#### Scenario: 根级 SKILL.md 自动包一层

- **WHEN** 压缩包根级直接是 `SKILL.md` 与 `scripts/run.py`，frontmatter 的 `name` 是 `demo`
- **THEN** 落盘结果是 `<目标>/demo/SKILL.md` 与 `<目标>/demo/scripts/run.py`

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

### Requirement: 技能包导入按 ZIP 结构识别

导入 SHALL 用 `zipfile` 解析请求体、以压缩包结构是否可打开判定是不是 zip，MUST NOT 依据文件扩展名决定收不收。`.zip` 与 `.skill` SHALL 走同一条路径；不能按 zip 打开的字节 SHALL 被拒绝。单次上传体积 SHALL 不超过 8 MiB。

#### Scenario: .skill 兼容别名

- **WHEN** 把一个合法 zip 改名为 `demo.skill` 后导入
- **THEN** 导入成功，落位与 `.zip` 相同

#### Scenario: 扩展名说谎

- **WHEN** 一个 `.zip` 文件里实际是纯文本
- **THEN** 导入被拒绝，提示重新打包成 zip

#### Scenario: 超限

- **WHEN** 上传超过 8 MiB 的压缩包
- **THEN** 返回 413，提示删掉不必要的大文件后重试

### Requirement: 技能包落位到所选层级

导入 SHALL 接受 `user` 与 `project` 两个层级，缺省 SHALL 是 `user`。用户级 SHALL 写到 `$MINIHNS_HOME/skills/<name>`；项目级 SHALL 写到宿主默认 workspace 的 `.mini-harness/skills/<name>`。写盘 SHALL 先把新内容完整落到临时目录、替换前 SHALL 先把同名旧副本备份到同层隐藏容器，最后再替换；失败 MUST NOT 留下半成品，也 MUST NOT 丢已有副本。

#### Scenario: 默认用户级

- **WHEN** 请求不带层级字段导入一个合法包
- **THEN** 技能出现在用户级，`GET /skills` 的 `layer` 是 `user`

#### Scenario: 项目级

- **WHEN** 请求指定 `project` 导入一个合法包
- **THEN** 技能落在 `<workspace>/.mini-harness/skills/<name>`，`layer` 是 `project`

#### Scenario: 写盘失败不留残骸

- **WHEN** 目标目录不可写
- **THEN** 返回错误，目标位置没有半成品目录

#### Scenario: 目标层不可写时旧副本一个都不丢

- **WHEN** 用户级与项目共享层各有一份同名技能，导入时选「项目级」并要求覆盖，而项目级目标路径建不出来（返回 500）
- **THEN** 两层的旧副本仍在原位置、内容仍是旧版，`GET /skills` 里该名字的计数仍为 1，且各层根下没有残留的临时目录或备份容器

### Requirement: 同名冲突与覆盖

导入前 SHALL 检查目标名字是否已存在于任一层或目标目录。已存在且请求未要求覆盖时 SHALL 返回 409 并零写入；要求覆盖时 SHALL 在所选层级写入并删除其它层的同名副本，保证列表只剩一份。同名目标是内置层时 SHALL 拒绝覆盖。

#### Scenario: 同名跨层取消

- **WHEN** 项目级已有 `shadow-demo`，用户以默认用户级导入同名包且不覆盖
- **THEN** 返回 409，用户级目录不被创建，列表仍只有一行 `shadow-demo`

#### Scenario: 覆盖后只剩所选层

- **WHEN** 上一场景改为要求覆盖
- **THEN** 包落在用户级，项目级同名副本被删除，列表一行且 `layer` 是 `user`

#### Scenario: 内置层不可覆盖

- **WHEN** 导入一个名为 `skill-creator` 的包并选择覆盖
- **THEN** 返回 409，包内内置目录不被改动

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
