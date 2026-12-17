## ADDED Requirements

### Requirement: 意见反馈弹窗

左栏头像菜单的「意见反馈」SHALL 打开应用内弹窗（`role="dialog"`、Esc / 遮罩 / 关闭按钮可关、焦点进卡片），MUST NOT 再直接 `window.open` 到 GitHub。

弹窗 SHALL 含：正文（必填）、反馈 token、可选「记住到本机（0600）」、帮助文案「fine-grained PAT，仅需 `issues: write`，只存在本机」。token 输入 MUST 是 `type="password"`、`autoComplete="off"`，MUST NOT 写入 `localStorage`/`sessionStorage`/URL，提交后 SHALL 立即清空（成功与失败都清）。未配置（`configured: false`）且 token 为空时提交按钮 SHALL `disabled`；已配置时 SHALL 显示「已配置，可替换」并以留空表示沿用。

成功 SHALL 显示 issue 链接；失败 SHALL 显示宿主错误信封的 `detail`（具体原因），表单保留、token 已清空，MUST NOT 假装成功。

#### Scenario: 未配置必填

- **WHEN** `configured: false` 且 token 输入为空
- **THEN** 提交按钮 `disabled`；token 输入 `type="password"`

#### Scenario: 已配置可替换

- **WHEN** `configured: true`
- **THEN** 显示「已配置，可替换」，留空即沿用；输入框仍为 `type="password"`

#### Scenario: 失败给具体原因

- **WHEN** 宿主回 422 `FEEDBACK_TOKEN_INVALID`
- **THEN** 弹窗显示该 detail，不显示成功态，输入框已清空

#### Scenario: token 不落浏览器

- **WHEN** 输入 token 并提交（无论成败）
- **THEN** `localStorage` 与 `sessionStorage` 里没有任何值等于该 token
