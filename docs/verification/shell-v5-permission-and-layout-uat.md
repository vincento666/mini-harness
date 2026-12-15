# shell-v5-permission-and-layout：UAT 观察表

执行者与判决者都不得是实现者；需要 tty 或屏幕观感的场次先问人「继续代跑还是人来跑」。

- 执行与判决：独立浏览器代理（2026-12-15），栈 = 真实 host（mock fixture `shell/e2e/fixtures/permission-write.json`，双开 `--allow-auto-approval --allow-danger-full-access`）+ `minihns web` 静态壳（`shell/dist`）
- 地址：`http://127.0.0.1:19620/`；初判 6 PASS / 2 FAIL，复核两项均改判 PASS；最终 7 PASS + 1 PWF（U8 由 seam ⑥ 黑盒与组件测试覆盖），总判决 PASS
- 代码复核后的小修（下拉改 `fixed` 浮层、触发器补 `aria-haspopup`/`aria-expanded`、菜单项逐字、`settings-panel` 自带 dialog 语义）不影响上表观察值；修后 `shell-gates` 全绿

| 场 | 操作 | 观察点 | 判决 | 证据 |
|---|---|---|---|---|
| U1 | 打开壳，看左栏 | 标题行「会话」右侧恰有四个图标按钮（新建会话 / 自定义新建会话 / 新建分组 / 设置），底部没有大按钮 | PASS | 快照与截图：四个图标按钮齐全，底部只有「暂无会话」与「未分组」 |
| U2 | 点设置图标 | 居中浮窗；侧栏高度与滚动范围不变；Esc、点遮罩、关闭按钮都能关；焦点回到设置按钮 | PASS | 浮窗居中（「设置」标题 + 四层内容），Esc 后 DOM 中 dialog 消失 |
| U3 | hover 分组组头点「…」 | 菜单从触发点弹出（圆角、阴影、`position: fixed`），打开时触发器保持高亮；点外部或滚动左栏关闭；列表不被撑开 | PASS（复核） | 初判 FAIL 因只在「未分组」组头找按钮——设计上该组头没有任何按钮；新建「分组A」后 hover 出现 `+`/`…`，点「…」弹出四项浮层，Esc 与点外部均关闭 |
| U4 | 看 composer | 权限控件在模型控件右侧，28px chip，显示当前模式；下拉恰三项；窄窗口只留图标 | PASS | chip 文案「权限：工作区可写」，下拉三项：只读 / 工作区可写 / 完全访问 |
| U5 | 切「只读」后发一条会写文件的消息 | 控件先显示「待生效」，该轮开始时消失；画布出现围栏卡说明不可写 | PASS（复核） | 初判 FAIL 因未展开收起的轮；服务端日志该轮 `turn/start.sandbox=read-only`、`tool/result=DENIED_BY_FENCE`、`turn/end.stop_reason=FENCE_DENIED`；点「展开本轮过程」后出现围栏卡「当前只读档位不允许写 notes.md」 |
| U6 | 切回「工作区可写」再发同一条消息 | 写成功，无审批条 | PASS | 第二条消息正常完成，chip 恢复「工作区可写」，无审批条 |
| U7 | 宿主双开时切「完全访问」 | 先出现风险确认复选；勾选前确认禁用；确认后写操作不再要求审批 | PASS | 弹窗「确认启用完全访问？」+ 未勾选时「启用完全访问」禁用；勾选后可确认 |
| U8 | 宿主未双开时看「完全访问」 | 该项禁用并给出缺哪个启动开关，点击不发请求 | PWF | 本栈双开两个开关（U7 需要）；禁用态与错误码由 seam ⑥ 黑盒 `test_an_unavailable_axis_is_permission_unavailable` 与组件测试 `宿主未双开时完全访问项禁用并给原因` 覆盖 |
| U9 | 刷新页面 | 权限控件仍是最后一条 `turn/start` 的模式，不回到创建值 | PASS | 刷新后 chip 仍显示上次切到的「工作区可写」 |

## 初判 → 处置 → 复判

1. **U3 初判 FAIL（分组「…」菜单不存在）**：复核确认是观察对象选错——「未分组」组头按设计没有任何按钮（主规格既有条款）。新建「分组A」后菜单出现且 Esc / 点外部关闭，复判 PASS。
2. **U5 初判 FAIL（没有围栏卡）**：围栏卡在收起的轮里，需点「展开本轮过程」。服务端日志该轮确为 `DENIED_BY_FENCE` / `FENCE_DENIED`；展开后卡片可见，复判 PASS。
3. 两个 FAIL 都不是产品缺陷，未改动实现。
