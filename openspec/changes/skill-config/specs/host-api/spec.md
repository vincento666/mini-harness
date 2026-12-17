## ADDED Requirements

### Requirement: 技能目录与启用开关端点

宿主 SHALL 提供 `GET /skills`：返回 `{"skills": [{"name", "description", "source", "layer", "enabled"}]}`，按 `name` 升序；`source` SHALL 是该技能来源 `SKILL.md` 的路径，`layer` SHALL 是它来自哪一层（`project` / `project-shared` / `user` / `bundled` / `preset:<id>`）；`enabled` SHALL 反映 `skills.json` 的当前状态；该端点 SHALL **列出禁用项**（否则无法再打开）。发现根 SHALL 与装配期同源：宿主默认 `workspace`，没有就用宿主启动目录。

宿主 SHALL 提供 `PATCH /skills/{name}`，请求体 `{"enabled": <bool>}`。成功 200 回 `{"skill": {name, description, source, enabled}}` 并原子写 `skills.json`；请求体不是 JSON 对象、缺 `enabled` 或 `enabled` 不是布尔 → 400 `INVALID_ARGUMENT` 且不写盘；`{name}` 不在当前发现结果里 → 404 `SKILL_NOT_FOUND` 且不写盘。两个端点 SHALL 走既有 Bearer 鉴权、来源栅栏与变更类限流；`PATCH` SHALL 计入变更类限流。`/health.protocol` SHALL 保持 `1`，MUST NOT 新增 `capabilities` 键。

#### Scenario: 列表带来源与启用态

- **WHEN** 项目目录里有一个 `review` 技能、`skills.json` 禁用 `tdd`
- **THEN** `GET /skills` 回两条：`review`（`enabled: true`，`source` 指向其 `SKILL.md`）与 `tdd`（`enabled: false`），按名字升序

#### Scenario: 切换后往返一致

- **WHEN** `PATCH /skills/review` 体 `{"enabled": false}`，随后再 `GET /skills`
- **THEN** 第一次回 200 且 `skill.enabled` 为 `false`；第二次列表里 `review` 仍是 `enabled: false`；宿主重启后仍为 `false`

#### Scenario: 不存在的技能不改盘

- **WHEN** `PATCH /skills/nope` 体 `{"enabled": false}`，且此前没有 `skills.json`
- **THEN** 回 404 `SKILL_NOT_FOUND`，`skills.json` 不被创建

#### Scenario: 坏请求体不改盘

- **WHEN** `PATCH /skills/review` 体 `{"enabled": "yes"}` 或 `{}`
- **THEN** 回 400 `INVALID_ARGUMENT`，`skills.json` 不被创建或改写

### Requirement: 技能详情与按路径导入

宿主 SHALL 提供 `GET /skills/{name}`：200 回 `{"skill": {name, description, source, layer, enabled}, "body": <去掉 frontmatter 的正文>}`；`{name}` 不在当前发现结果里 → 404 `SKILL_NOT_FOUND`。正文 SHALL 复用 `skill` 工具的同一条读取路径（同样有 32 KiB 截断提示），MUST NOT 返回未经截断的任意长度文件。

宿主 SHALL 提供 `POST /skills/import`，请求体 `{"path": <本机 .zip 的绝对路径>}`，把包解到用户级目录 `$MINIHNS_HOME/skills/<name>/`：成功 201 回 `{"skill": {..., "layer": "user"}}`；包内形状不合法（绝对路径、`..`、符号链接、多个顶层目录、文件放在根上、缺 `<name>/SKILL.md`、目录名不是 kebab-case、解压后超过 4 MiB、文件数超过 200）→ 400 `INVALID_ARGUMENT`；目标目录已存在 → 409 `SKILL_EXISTS`；`path` 不是存在的 `.zip` 或超过 8 MiB → 400 `INVALID_ARGUMENT`。导入后项 MUST 真的能被发现：`SKILL.md` 过不了发现时，宿主 SHALL 撤掉刚写的目录并回 400，MUST NOT 留下半成品。两个端点 SHALL 复用既有 Bearer 鉴权、来源栅栏与变更类限流；`/health.protocol` SHALL 仍为 `1`，MUST NOT 新增 `capabilities` 键。

#### Scenario: 详情返回正文

- **WHEN** `GET /skills/review`
- **THEN** 回 200，`skill.layer` 是 `project`，`body` 首行不是 `---` 且不含 `name: review`

#### Scenario: 未知技能的详情是 404

- **WHEN** `GET /skills/nope`
- **THEN** 回 404 `SKILL_NOT_FOUND`

#### Scenario: 导入成功后落进用户层

- **WHEN** `POST /skills/import` 指向一个合法包 `<tmp>/imported.zip`（内含 `imported/SKILL.md` 与 `imported/scripts/helper.py`）
- **THEN** 回 201，`skill.layer == "user"`，`source == <home>/skills/imported/SKILL.md`，`scripts/helper.py` 落盘，随后 `GET /skills` 里能查到 `imported`

#### Scenario: 重名导入是 409

- **WHEN** 同一个包再导入一次
- **THEN** 回 409 `SKILL_EXISTS`，用户目录里那份不被覆盖

#### Scenario: 越界路径的包被拒

- **WHEN** 包里含 `evil/../../escaped.txt`
- **THEN** 回 400 `INVALID_ARGUMENT`，`<home>/escaped.txt` 与 `<home>/skills/evil` 都不存在

#### Scenario: 不合格的 SKILL.md 回滚

- **WHEN** 包里 `SKILL.md` 只有 `name` 没有 `description`
- **THEN** 回 400 `INVALID_ARGUMENT`，`<home>/skills/<name>` 不存在（不留半成品）

#### Scenario: 非 zip 路径被拒

- **WHEN** `POST /skills/import` 指向一个 `.txt`
- **THEN** 回 400 `INVALID_ARGUMENT`

