## ADDED Requirements

### Requirement: 技能目录与启用开关端点

宿主 SHALL 提供 `GET /skills`：返回 `{"skills": [{"name", "description", "source", "enabled"}]}`，按 `name` 升序；`source` SHALL 是该技能来源 `SKILL.md` 的路径；`enabled` SHALL 反映 `skills.json` 的当前状态；该端点 SHALL **列出禁用项**（否则无法再打开）。发现根 SHALL 与装配期同源：宿主默认 `workspace`，没有就用宿主启动目录。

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
