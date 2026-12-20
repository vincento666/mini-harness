## ADDED Requirements

### Requirement: 设置页技能面板的单句说明

设置 →「技能」页 SHALL 只展示一句话说明，长度不超过 60 个字符。该句 MUST NOT 出现 `~/.mini-harness` 这类内部路径、目录层级名、`rank` 或「内置层最弱」这类优先级细节；它 SHALL 表达「导入技能包会自动安装到所选层级，也可以手动放入技能目录后重新扫描」。该节点 SHALL 带 `data-testid="skills-desc"` 供 DOM 断言。

#### Scenario: 说明只有一句

- **WHEN** 打开设置 →「技能」页
- **THEN** `skills-desc` 的文本按句号切分只有一句，长度 ≤ 60，且不含 `/` 与 `~`

#### Scenario: 说明钉住那句文案的语义要点

- **WHEN** 读取 `skills-desc` 的文本
- **THEN** 同时含「自动安装到所选层级」「手动」「重新扫描」三个要点，缺一即判失败（换一句 40 字但不同义的文案不能通过）

#### Scenario: 不暴露内部规则

- **WHEN** 读取该节点文本
- **THEN** 不含「rank」「内置层最弱」「.mini-harness」这类实现细节

### Requirement: 技能导入的层级选择与冲突确认

技能页 SHALL 提供文件选择器（接受 `.zip` 与 `.skill`）与「用户级 / 项目级」二选一，缺省 SHALL 是用户级。选中文件后 SHALL 直接上传字节，MUST NOT 要求用户填写宿主路径。成功后 SHALL 重新拉取技能列表并显示「已安装到哪一层」；失败 SHALL 显示不含内部错误码的可操作文案；同名冲突 SHALL 弹出确认框，提供「覆盖」与「取消」，取消后列表 MUST NOT 新增重复行。

#### Scenario: 默认用户级导入

- **WHEN** 不切换层级直接选一个合法 `.skill` 包导入
- **THEN** 发一次带 `X-Skill-Layer: user` 的 POST，成功后重拉 `GET /skills`，新行层徽标是「用户」

#### Scenario: 项目级导入

- **WHEN** 选「项目级」后导入一个合法 `.zip`
- **THEN** 新行层徽标是「项目」

#### Scenario: 同名冲突取消

- **WHEN** 目标名字已在项目级，导入时弹出冲突框后点「取消」
- **THEN** 列表同名行仍是 1 行，磁盘没有新副本

#### Scenario: 错误文案可操作

- **WHEN** 导入一个缺少 `SKILL.md` 的包
- **THEN** 提示含「SKILL.md」与下一步，且不含 `INVALID_ARGUMENT` 或 `SKILL_` 前缀
