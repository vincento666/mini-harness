## ADDED Requirements

### Requirement: 密钥输入只写不读且提交即清

设置面板与首次启动引导的 API Key 输入 SHALL 只提交给宿主，MUST NOT 从宿主读回或回显；提交成功后 SHALL 立即清空该输入（含同表单的宿主访问令牌），提交失败 SHALL 保留输入以便重试。输入 MUST NOT 写入 localStorage、MUST NOT 进入 URL、MUST NOT 出现在页面正文；宿主错误里的密钥值 MUST NOT 被渲染。编辑已有 provider 时输入仍留空，占位文案说明「已保存密钥，留空则继续使用」。
#### Scenario: 提交成功后清空
- **WHEN** 在设置面板填入 API Key 并保存成功
- **THEN** 进入模型选择步骤时 `provider-token` 的值已为空，宿主访问令牌输入也清空
#### Scenario: 提交失败保留
- **WHEN** 保存返回 `CREDENTIALS_WRITE_FAILED` 或 `CREDENTIALS_UNAVAILABLE`
- **THEN** 输入框仍保留用户填的值以便重试，错误文案只显示宿主 detail，不含密钥
#### Scenario: 不落 localStorage
- **WHEN** 完成一次保存并刷新页面
- **THEN** `localStorage` 的所有值里都不含该密钥，页面正文也搜不到它
#### Scenario: 编辑不回显
- **WHEN** 打开一条已有 provider 的编辑表单
- **THEN** 密码输入为空，占位文案说明「已保存密钥，留空则继续使用」，`GET /api/providers` 只回 `has_token`
