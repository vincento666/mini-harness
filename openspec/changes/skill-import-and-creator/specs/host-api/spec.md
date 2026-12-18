## ADDED Requirements

### Requirement: 技能包导入端点

`POST /skills/import` SHALL 接收裸字节请求体（最大 8 MiB），并把包解到用户级技能目录。成功 SHALL 返回 201 与 `{"skill": {name, description, source, layer, enabled}}`；请求体不是 ZIP、结构或内容校验失败 SHALL 返回 400 `INVALID_ARGUMENT`；超过 8 MiB SHALL 返回 413 `SKILL_TOO_LARGE`。错误 `detail` SHALL 是面向用户的中文、不含内部码与宿主路径。

#### Scenario: 成功导入

- **WHEN** 用合法 zip 字节调用端点
- **THEN** 返回 201，`skill.source` 指向实际落盘位置

#### Scenario: 非 ZIP 字节

- **WHEN** 请求体是纯文本
- **THEN** 返回 400 `INVALID_ARGUMENT`，`detail` 说明不是有效的 zip

#### Scenario: 超限

- **WHEN** 请求体超过 8 MiB
- **THEN** 返回 413 `SKILL_TOO_LARGE`
