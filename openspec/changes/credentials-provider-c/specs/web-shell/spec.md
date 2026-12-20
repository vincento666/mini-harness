## ADDED Requirements

### Requirement: 密钥 detail 的壳侧遮蔽

壳在渲染模型服务保存失败、模型列表失败与模型确认失败的错误 detail 时，SHALL 把本次已提交过的 API Key 与宿主访问令牌的完整字面值替换为 `***`；该兜底覆盖首次保存与选模型阶段的第二次保存（含设为默认）。遮蔽 MUST NOT 依赖从宿主读回密钥。密钥输入的清空、浏览器存储禁令与编辑不回显由父 change `credentials-provider` 的「密钥输入只写不读且提交即清」承载；本要求只补充壳侧渲染兜底，不重复定义存储与清空语义。
#### Scenario: 第二次保存失败也遮蔽
- **WHEN** 首次保存成功后进入模型步骤，第二次 `POST /api/providers`（保存模型）失败且 detail 回显本次输入的 API Key
- **THEN** `provider-error` 显示 detail，但其中的密钥被替换为 `***`
#### Scenario: 首次保存失败保留并遮蔽
- **WHEN** 首次保存返回 `CREDENTIALS_WRITE_FAILED`，detail 回显刚输入的 API Key
- **THEN** 密码输入保留原值；`provider-error` 中的密钥被替换为 `***`
#### Scenario: 模型列表 detail 不泄露
- **WHEN** `POST /api/providers/{id}/models` 的 detail 含本次输入的 API Key
- **THEN** `provider-models-detail` 中不出现该值
