## ADDED Requirements

### Requirement: 设置里的技能页

设置浮窗 SHALL 新增「技能」页（`data-testid="settings-tab-skills"` / `settings-skills`），内容由独立组件 `SkillsSettings` 提供，MUST NOT 把列表与开关内联进 `SettingsPanel` 的既有段落（避免与 0.1.5 线的「审批与沙箱」段冲突）。该页 SHALL 在**被选中时**发起一次 `GET /api/skills`，切到别的页再切回来 SHALL 重新发起（等价于重新扫描）；打开设置但从未切到该页时 MUST NOT 发这个请求。页面逐行显示技能名、来源路径、描述与启用开关（`data-testid="skill-toggle"`），并提供「重新扫描」（`data-testid="skills-rescan"`）重发 `GET /api/skills`。切换开关 SHALL 调用 `PATCH /api/skills/{name}`，成功后用响应里的 `skill` 更新该行（MUST NOT 重拉整表），失败 SHALL 保留原开关状态并在页内显示错误文本（`data-testid="skills-error"`）。页面 SHALL 用静态文案说明投放目录：用户级 `~/.mini-harness/skills/<name>/SKILL.md`、项目级从当前目录向上逐级的 `.mini-harness/skills/<name>/SKILL.md` 与 `.minihns/skills/<name>/SKILL.md`；MUST NOT 在页面里提供文件编辑或目录选择。`GET` 返回空列表时 SHALL 显示空态文案而不是错误。

#### Scenario: 列出技能与来源

- **WHEN** 切到设置 →「技能」，宿主 `GET /api/skills` 回 `review`（`enabled: true`，来源 `/w/.mini-harness/skills/review/SKILL.md`）与 `tdd`（`enabled: false`）
- **THEN** 页面出现两行，`review` 行显示来源路径与勾选态，`tdd` 行未勾选；打开设置但没切到「技能」页时 `GET /api/skills` 计数为 0

#### Scenario: 关闭开关发出 PATCH

- **WHEN** 点击 `review` 行的启用开关
- **THEN** 壳发出恰一次 `PATCH /api/skills/review`，体为 `{"enabled": false}`；响应 200 后该行仍未勾选，且没有第二次 `GET /api/skills`

#### Scenario: 失败保留原状态

- **WHEN** `PATCH /api/skills/review` 回 404 `SKILL_NOT_FOUND`
- **THEN** `review` 行保持勾选，`skills-error` 显示该错误文本，「重新扫描」仍可点

#### Scenario: 重新扫描重发列表

- **WHEN** 在技能页点击「重新扫描」
- **THEN** 壳再发一次 `GET /api/skills`，响应里的新条目立即出现在页面上

#### Scenario: 空列表不是错误

- **WHEN** `GET /api/skills` 回 `{"skills": []}`
- **THEN** 页面显示空态提示，`skills-error` 不存在
