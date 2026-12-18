# session-hierarchy-dsh 验证记录

- 基线：`integration/nightly-2026-12-18` @ `24db8fe`
- 分支：`change/session-hierarchy-dsh`
- 范围：主会话区层级/图标按下述五点对齐；设置浮窗改为真正的模态遮罩。

## 门禁实测

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `cd shell && npx tsc --noEmit` | 通过（退出码 0） |
| 构建 | `cd shell && npm run build` | 通过（退出码 0） |
| 单测 | `cd shell && UV_FROZEN=1 npx vitest run` | 84 文件 / 681 用例全过 |
| e2e | `cd shell && UV_FROZEN=1 npx playwright test -c playwright.config.ts` | 77 passed / 2 skipped（审计截图 spec 默认跳过） |

> `UV_FROZEN=1` 只用于绕开本机 `uv run` 在无网时重新解析 `aiohttp` 的失败；不是代码改动。

## 截图

- 主会话层级 1440：[hierarchy-1440.png](hierarchy-1440.png)
- 主会话层级 720：[hierarchy-720.png](hierarchy-720.png)
- 设置遮罩 1440：[settings-1440.png](settings-1440.png)
- 设置遮罩 720：[settings-720.png](settings-720.png)

重新生成：`cd shell && SESSION_HIERARCHY_AUDIT=1 UV_FROZEN=1 npx playwright test -c playwright.config.ts session-hierarchy-audit`。

## 判据对照

1. 标题行只有一个可点区域且位于左侧：`turn-group` 是唯一的原生 `button`，内部无第二个 `button`；按钮文本恒等于标题，箭头紧跟标题。
2. 正文不在折叠容器内：`message-row` 永不进入 `[role="region"]` 或 `turn-block`；轮标题收起时最终回复仍可见。
3. 无步骤占位文案：`StepGroup` 与其「步骤 N」已删除；画布不存在 `step-*` 测试节点。
4. 图标口径：主会话区只用 `data-icon` 事件语义图标；`kapok-icon` 只允许出现在 composer 左上相位与侧栏品牌。
5. 缩进：轮标题、思考行、工具行标题同一条左缘（e2e 断言 `toBeCloseTo`）；只有末端行展开体再缩进 12px。
6. 设置浮窗：遮罩 `fixed inset-0`、不透明度 1、`z-dialog` 高于侧栏/主列/画布、浮窗居中、点遮罩与 Esc 均可关。

## 与 dsh 的偏离

- 手头没有 dsh 会话区的可执行一手实现/截图，只能按用户给出的现状图与文字对齐；层级采用「轮标题 → 过程行」两层。
- 过程行仍保留右侧「详情 / 查看变更」动作与展开箭头；只有轮标题做到「标题 + 箭头」全左对齐。
- 纯正文轮不画折叠行；只有思考的轮用「分析」作为轮标题，dsh 对这类轮是否也保留聚合标题未核实。
- 轮标题的图标取该轮主导工具分类；同一轮混合多类工具时只显示主导类图标，dsh 的聚合图标口径未核实。
- 正文与过程行按事件流同级交错；旧实现把中间正文收进交互容器，本轮改为始终可见。

## 坏味道

- `shell.css` 里 `.interaction*` / `.sgroup*` 两组样式已无消费者（约 300 行），本轮未清理。
- `TurnGroupRow.steps / toolCalls / stats` 仍由 `transcript.ts` 计算，但画布已不再消费。
- `openspec/changes/interaction-summary-collapse` 的规格仍描述已删除的交互容器与步骤层；规格与实现已不一致，归档/合并前必须同步。
- 设置浮窗依赖 `createPortal` 到 `body`；`.profile-wrap` 与 `.profile-popover` 的层级本轮才压回 token 层，历史上是硬编码 70/55。
- `v15-attachments` 原有 mock 附件 id 被宿主校验拒绝，本轮改为真实上传；属既有失败，不是层级改动引入。
