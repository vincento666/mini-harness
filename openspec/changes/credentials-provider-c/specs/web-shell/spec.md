## ADDED Requirements

### Requirement: 密钥输入只写不读

壳的模型服务 API Key 输入 SHALL 只提交给宿主，MUST NOT 从宿主读回或回显；保存成功 SHALL 立即清空该输入与同表单的宿主访问令牌输入，保存失败 SHALL 保留输入以便重试。API Key MUST NOT 写入 `localStorage` 或 `sessionStorage`、MUST NOT 进入 URL、MUST NOT 出现在页面正文或浏览器控制台日志。宿主错误 detail 或模型列表 detail 若包含本次输入过的完整值，壳 SHALL 在渲染前将其替换为 `***`。设置页对已有 provider SHALL 只显示「已保存密钥 / 未填写密钥」；编辑时密码输入留空并提示「已保存密钥，留空则继续使用」。宿主访问令牌按既有鉴权机制保存在 `minihns.web.token`，不属于本条的存储禁止范围。
#### Scenario: 保存成功后清空且不再上送
- **WHEN** 在启动引导填入 API Key 与宿主访问令牌并保存成功，随后选择模型
- **THEN** 进入模型步骤后没有带值的密钥输入；第二次 `POST /api/providers`（保存模型）的请求体不含 `token`；`localStorage`、`sessionStorage` 与页面正文都不含该 API Key
#### Scenario: 保存失败保留并遮蔽
- **WHEN** 保存返回 `CREDENTIALS_WRITE_FAILED`，且 detail 里回显了刚输入的 API Key
- **THEN** 密码输入仍保留该值；`provider-error` 显示 detail，但其中的密钥被替换为 `***`
#### Scenario: 编辑不回显
- **WHEN** 打开一条已有 provider 的编辑表单
- **THEN** 密码输入为空，占位文案是「已保存密钥，留空则继续使用」；列表只显示「已保存密钥」，界面与浏览器存储里都没有 token 值
#### Scenario: 只显示存在性
- **WHEN** 宿主返回一条 `has_token` 为 true 的 provider
- **THEN** 设置页只渲染「已保存密钥」，MUST NOT 渲染 token 的任何字符或可逆派生值
