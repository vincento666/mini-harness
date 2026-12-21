# 功能覆盖矩阵

能力只映射到原型中可见的现有工作台行为；按钮与链接用于状态展示和场景跳转，不模拟宿主执行结果。

| 能力名（data-comp） | 覆盖场景 | 可见状态 / 校验点 |
|---|---|---|
| `model-service-setup` | 01、02、03、12 | 首次配置；预设选择、自定义服务、服务地址与模型名；高级展开含代理地址；设置中编辑服务 |
| `access-token-dialog` | 02、03、04、12 | 未配置、弹窗打开、密码隐藏、已保存后更新入口；毛玻璃遮罩 |
| `model-list-fetch` | 02、13 | 手动测试连接、重新获取入口 |
| `model-list-loading` | 13 | 加载中；骨架占位、不可选择提示 |
| `model-list-success` | 13 | 成功；下拉候选项与当前选中模型 |
| `model-list-fallback` | 13 | 拉取失败回落；沿用上次可用列表并提供重试 |
| `session-create` | 01、03、05、06、11 | 新建会话入口；完成首次配置后进入空壳；选择工作目录后开始会话 |
| `workspace-directory` | 05、06、09、12 | 选择工作目录、打开工作目录、默认工作目录设置 |
| `session-list` | 05、07、11 | 会话分组、最近会话、hover 高亮、当前选中、重新打开 |
| `session-menu` | 07、11 | 会话菜单入口；用于重命名与删除的操作位置 |
| `session-search` | 05–16 | 会话搜索入口 |
| `message-flow` | 07、08、09 | 用户消息与助手回复的消息流 |
| `message-composer` | 07–09 | 输入框默认态、占位提示与聚焦样式 |
| `message-send` | 07–09 | 发送入口 |
| `thinking-block` | 08 | 思考块展开态，可折叠查看过程摘要 |
| `tool-call-running` | 08 | 工具调用运行中；文件范围、执行状态与进度提示 |
| `tool-call-success` | 07 | 工具调用成功并收起为简洁结果卡片 |
| `tool-call-failed` | 09 | 工具调用失败、详情折叠、可读错误与重试入口 |
| `approval-request` | 10 | 审批请求卡片；批准、拒绝、本次会话内允许 |
| `sandbox-mode` | 10、16 | 只读、工作区可写、完全访问受限入口 |
| `sandbox-restricted` | 16 | 完全访问未开放；解释受限原因与可用模式 |
| `context-compaction` | 14 | 上下文接近上限提醒、查看摘要与立即整理入口 |
| `usage-meter` | 14 | 输入 / 输出 token 数、上下文占比、生成速率 |
| `session-restore` | 05、07、11、15 | 历史会话重新打开；宿主重启后恢复提示与入口 |
| `connection-error` | 15 | 模型服务断开；保留会话并显示可读提示 |
| `host-unreachable` | 15 | 宿主不可达时的恢复提示；重新打开工作台后尝试恢复 |
| `request-rejected` | 09、10、15 | 工具失败或审批拒绝时保留上下文并提供重试 / 调整入口 |
| `connection-retry` | 15 | 重新连接入口 |
| `settings-model-service` | 12 | 模型服务设置、服务地址、默认模型、令牌更新 |
| `settings-default-directory` | 12 | 默认工作目录设置 |
| `settings-approval-sandbox` | 10、12、16 | 审批与沙箱规则查看和调整入口 |
| `scene-navigation` | 01–16、index | 场景导航与完整页面切换 |

| `workspace-menu` | 05–16 | 工作区更多操作入口 |
| `message-attachment` | 07–09 | 为当前消息添加上下文入口 |

## 通用状态覆盖

| 状态 | 覆盖位置 | 表现 |
|---|---|---|
| default | 所有表单与卡片 | 默认边框、底色、文字层级 |
| hover | 01 预设卡、侧栏会话项、会话行、按钮与场景卡 | 背景 / 边框变化与轻微浮起 |
| focus-visible | 按钮、链接、输入框、选择器、折叠项 | 2px 描边，2px offset |
| disabled | 02 / 03 配置相关可禁用示例、按钮规则；16 完全访问选项 | 降低不透明度并禁止交互暗示 |
| loading | 08 工具运行、13 模型列表加载 | 运行徽标、旋转指示与骨架占位 |
| error | 09 工具失败、13 列表回落、15 连接断开 | 错误说明、保留上下文、重试入口 |
