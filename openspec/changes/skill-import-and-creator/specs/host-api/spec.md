## ADDED Requirements

### Requirement: 技能包导入端点

`POST /skills/import` SHALL 接收裸字节请求体（最大 8 MiB），可选请求头 `X-Skill-Layer: user|project`（缺省 `user`）与 `X-Skill-Overwrite: true|false`（缺省 false）。成功 SHALL 返回 201 与 `{"skill": {name, description, source, layer, enabled}}`；请求体不是 ZIP、结构或内容校验失败 SHALL 返回 400 `INVALID_ARGUMENT`；超过 8 MiB SHALL 返回 413 `SKILL_TOO_LARGE`；同名冲突 SHALL 返回 409 `SKILL_EXISTS`。错误 `detail` SHALL 是面向用户的中文、不含内部码与宿主路径。

#### Scenario: 成功导入

- **WHEN** 用合法 zip 字节调用端点
- **THEN** 返回 201，`skill.layer` 与 `skill.source` 指向实际落盘位置

#### Scenario: 层级非法

- **WHEN** 请求头是 `X-Skill-Layer: global`
- **THEN** 返回 400，提示层级只能是 user 或 project

#### Scenario: 同名冲突

- **WHEN** 同名技能已在任一层且请求未要求覆盖
- **THEN** 返回 409 `SKILL_EXISTS`，`detail` 点名已存在的层

#### Scenario: 覆盖

- **WHEN** 同一请求加 `X-Skill-Overwrite: true`
- **THEN** 返回 201，其它层同名副本被移除

#### Scenario: 非 ZIP 字节

- **WHEN** 请求体是纯文本
- **THEN** 返回 400 `INVALID_ARGUMENT`，`detail` 说明不是有效的 zip
