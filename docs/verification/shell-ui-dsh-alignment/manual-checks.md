# shell-ui-dsh-alignment · 交互手测记录

环境：真实 `minihns host --http --port 19500 --fixture e2e/fixtures/turns.json --allow-auto-approval` + `minihns web --port 19501 --upstream http://127.0.0.1:19500 --static-dir dist`（dist 为本次分支构建产物），系统 Chrome `/opt/google/chrome/chrome`，视口 1440×900。
方式：用 Playwright 驱动真实浏览器逐项点击（脚本化手测，不是纯人工点按），每条都读回 DOM 状态。命令可重放，原始输出如下。

## 逐项结果（原文）

```text
CHECK new-session {"previousSelected":null,"created":"68ced8ebb6de4beebcd3fbebf15248ad","changed":true,"canvas":true}
CHECK group-collapse {"expandedBefore":"true","expandedAfter":"false","bodyVisibleAfter":false,"expandedAgain":"true"}
CHECK turn-toggle {"turnOpenBefore":"false","turnOpenAfter":"true","stepVisible":true,"turnOpenFinal":"false"}
CHECK menus {"modelLabelBefore":"mock","modelItems":0,"modelMenu":true,"modelNames":[],"permissionItems":3,"fullDisabled":true,"fullReason":"完全访问未开放，需要服务端开启相应权限"}
CHECK settings-tabs {"profileVisible":true,"tabs":{"providers":true,"defaults":true,"approval":true},"closed":true}
CHECK feedback {"popup":true,"url":"https://github.com/login?return_to=https%3A%2F%2Fgithub.com%2Fvincento666%2Fmini-harness%2Fissues%2Fnew%3Ftitle%3D%255BUI%255D%2520..."}
CHECK approval-approve {"pending":true,"barGone":true,"inputDisabled":false,"focused":"composer-input"}
CHECK approval-deny {"pending":true,"barGone":true,"inputDisabled":false,"focused":"composer-input"}
CHECK model-menu-profiles {"items":3,"names":["DeepSeek 官方deepseek/deepseek-chat","本地 mockmock/mock","OpenAI 兼容openai/gpt-4o-mini"]}
```

截图脚本里的审批两条路径（同样读回 DOM）：

```text
interaction approval-approve {"bar":false,"inputDisabled":false,"focused":"composer-input","banner":false}
interaction approval-deny    {"bar":false,"inputDisabled":false,"focused":"composer-input","banner":false}
```

## 逐项解释

| # | 操作 | 观察 | 结论 |
|---|---|---|---|
| 1 | 点侧栏整行「新建会话」 | 当前选中会话从空变为新 id `68ced8eb…`，画布切到新会话 | 通过 |
| 2 | 新建分组「折叠验证组」后点组头 | `aria-expanded` true→false→true，折叠时 `.group-body` 不可见 | 通过（未分组固定展开，原型同） |
| 3 | 点轮次标题展开 / 收起 | `data-open` false→true→false，展开时 `.step` 可见，收起后步骤不占位 | 通过 |
| 4 | 点权限 chip | 三个权限项；「完全访问」`disabled=true`，并显示原因「完全访问未开放，需要服务端开启相应权限」 | 通过 |
| 5 | 点模型 chip（默认设置） | 菜单打开，但没有可切换项，显示「模型服务 未配置」引导 | 通过但受配置限制；预置 3 个 profile 后菜单列出 3 项并可勾选当前项（见上一段 `model-menu-profiles`） |
| 6 | profile 菜单 → 设置 | 菜单可见；设置打开后依次点三个页签，`settings-providers/defaults/approval` 均可见；Esc 关闭 | 通过 |
| 7 | profile 菜单 → 意见反馈 | 打开新标签到 GitHub issues 新建页（未登录时跳登录） | 通过（外链，不是内置表单） |
| 8 | 审批卡点「批准」 | 卡片消失、输入框恢复可用且获得焦点 | 通过 |
| 9 | 审批卡点「拒绝」 | 卡片消失、输入框恢复可用且获得焦点 | 通过 |
| 10 | 侧栏搜索 / 分组视图 / 新建分组三个按钮 | 只在尺寸测试与截图脚本中验证可见与可点，未逐项记录状态 | 部分覆盖（见 gaps.md） |
