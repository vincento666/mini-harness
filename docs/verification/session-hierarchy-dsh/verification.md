# session-hierarchy-dsh 验证记录

- 基线：`integration/nightly-2026-12-18` @ `24db8fe`
- 分支：`change/session-hierarchy-dsh`
- 范围（两轮，同一分支按提交分开）：
  1. 主会话区层级与图标对齐 dsh：轮标题是唯一 disclosure、正文不折叠、无「步骤 N」占位、保留 step 图标之间的竖线、事件语义图标；
  2. 收口三处并接两件新事：展开态恢复本轮统计、删掉无消费者的交互/步骤样式与第二套口径、修 `interaction-summary-collapse` 的规格漂移与 `v15-attachments` 的跨 change 触碰；新事是「启动落在门户」与「provider 图标三处投放」。

## 门禁实测（第二轮，改动全落盘后）

| 门禁 | 命令 | 结果 |
|---|---|---|
| 类型 | `cd shell && npx tsc --noEmit` | 通过（退出码 0） |
| 构建 | `cd shell && npm run build` | 通过（退出码 0） |
| 单测 | `cd shell && UV_FROZEN=1 npx vitest run` | 85 文件 / 678 用例全过 |
| e2e | `cd shell && UV_FROZEN=1 npx playwright test -c playwright.config.ts` | 79 passed / 5 skipped（跳过的是证据截图 spec，默认不重写 `docs/verification`） |

> `UV_FROZEN=1` 只用于绕开本机 `uv run` 在无网时重新解析 `aiohttp` 的失败；不是代码改动。
> `openspec validate --strict` **未跑**：本沙箱没有 `openspec` CLI（`command not found`），规格结构只能人工核对（每条 `### Requirement:` 下都有 `#### Scenario:`）。

## 截图

- 主会话层级 1440：[hierarchy-1440.png](hierarchy-1440.png)
- 主会话层级 720：[hierarchy-720.png](hierarchy-720.png)
- 设置遮罩 1440 / 720：[settings-1440.png](settings-1440.png)、[settings-720.png](settings-720.png)
- provider 图标 · composer 模型下拉：[provider-icons-1440.png](provider-icons-1440.png)
- provider 图标 · 设置列表：[provider-icons-settings-1440.png](provider-icons-settings-1440.png)
- provider 图标 · 表单头：[provider-icons-form-1440.png](provider-icons-form-1440.png)
- provider 图标 · 首次启动预设卡：[provider-icons-start-1440.png](provider-icons-start-1440.png)

重新生成：`cd shell && SESSION_HIERARCHY_AUDIT=1 UV_FROZEN=1 npx playwright test -c playwright.config.ts session-hierarchy-audit`。

## 判据对照

1. 标题行只有一个可点区域且位于左侧：`turn-group` 是唯一的原生 `button`，内部无第二个 `button`；按钮文本恒等于标题，箭头紧跟标题。
2. 正文不在折叠容器内：`message-row` 永不进入 `[role="region"]` 或 `turn-block`；轮标题收起时最终回复仍可见。
3. 无步骤占位文案：`StepGroup` 与其「步骤 N」已删除；画布不存在 `step-*` 测试节点。
4. 图标口径：主会话区只用 `data-icon` 事件语义图标；`kapok-icon` 只允许出现在 composer 左上相位与侧栏品牌。
5. 缩进：轮标题、思考行、工具行标题同一条左缘（e2e 断言 `toBeCloseTo`）；只有末端行展开体再缩进 12px。
6. 设置浮窗：遮罩 `fixed inset-0`、不透明度 1、`z-dialog` 高于侧栏/主列/画布、浮窗居中、点遮罩与 Esc 均可关。
7. 展开态统计：`turn-stats` 只在展开体里出现（收起态 `toHaveCount(0)`），文案为 `1 轮 · N 步 · N 次工具调用 · N 个文件`，有定稿步时补 `回合均值 N token/s`；`e2e/v2-groups.spec.ts` 同时在展开体顺序里钉住 `["turn-stats", "reasoning-row", "tool-row"]`。
8. 单一统计口径：`TurnGroupRow` 只有 `steps` / `counts` / `files`；工具调用数 = `counts` 求和、文件数 = 成功 `write`/`edit` 去重路径（`tests/core/transcript.test.ts`）；`InteractionView` 只剩六个字段，`object keys` 单测钉住不再有 `metrics`。
9. 启动落在门户：`e2e/v17-portal-start.spec.ts` 进会话 → `page.reload()` → `canvas-empty` 可见、`session-canvas` 计数 0、侧栏会话项仍在，再点进画布仍能打开。
10. provider 图标：`ProviderIcon` 单测钉四家品牌、16px、`aria-hidden`、`Claude`/`gpt-4.1` 别名、monogram 的稳定性与换名换色、端点数不到名字时取主机名首字母；`e2e/v18-provider-icons.spec.ts` 钉三处投放（下拉每行、设置列表与表单头、自定义走 monogram），`start-onboarding` 钉首次启动预设卡用品牌 mark。

## 「启动落在门户」的定位结论

壳里没有 URL 路由，也没有把 `currentSessionId` 写进 localStorage / 宿主快照再恢复的路径：`currentSessionId === null` 时画布直接渲染 `canvas-empty` 门户。因此**不需要改源码**，只需把行为钉住（`v17-portal-start`）。历史仍从侧栏进，符合要求。

## 与 dsh 的偏离

- 手头没有 dsh 会话区的可执行一手实现/截图，只能按用户给出的现状图与文字对齐；层级采用「轮标题 → 过程行」两层。
- 过程行仍保留右侧「详情 / 查看变更」动作与展开箭头；只有轮标题做到「标题 + 箭头」全左对齐。
- 纯正文轮不画折叠行；只有思考的轮用「分析」作为轮标题，dsh 对这类轮是否也保留聚合标题未核实。
- 轮标题的图标取该轮主导工具分类；同一轮混合多类工具时只显示主导类图标，dsh 的聚合图标口径未核实。
- 正文与过程行按事件流同级交错；旧实现把中间正文收进交互容器，本轮改为始终可见。
- 展开态统计恒带「1 轮」：层级已按轮展开，这个字段在当前结构里是常量。按用户原话保留；若要按 dsh 去掉，只需删这一个 `<span>`。
- provider 品牌 SVG：OpenAI 用官网 `favicon.svg`（裁到 knot 的 viewBox），DeepSeek / Anthropic / OpenRouter 用 Simple Icons（CC0）。四家都取到了可用 mark，**没有**出现「拿不到可商用 SVG」而必须 monogram 兜底的情况；monogram 只服务自定义端点。
- 自定义端点的 monogram 名字取端点主机名（`https://lab.example.com/v1` → `L`），否则所有自定义 provider 都从 `https` 取到同一个字母、哈希配色失去区分度；认品牌时仍按整串匹配，所以 `https://api.deepseek.com` 这类自定义端点会显示鲸鱼而不是 monogram。

## 跨 change 触碰（验收时请单独看）

- `shell/e2e/v15-attachments.spec.ts` 属于 `composer-attachments` 那条 change。它原有的 mock 附件 id（`att-1`）被宿主 `POST /messages` 校验拒绝（400），基线就红；本轮改为真实 `/attachments` 上传，**断言的语义值不变**。代码里已就地写注释说明原因，本文件与 PR 描述同步标注，避免被当成层级改动引入的回归。

## 坏味道

- `docs/verification/interaction-summary-collapse/` 的 17 张截图被全量 e2e 重写：`v5/v6/v9/v10/v11/v12/v13/v14` 这几个 spec 默认就写那个目录。本轮把重写结果**撤销**（不属于本 change），但根因还在——截图证据目录与 spec 生命周期耦合，谁跑全量 e2e 都会脏别人。
- 设置浮窗依赖 `createPortal` 到 `body`；`.profile-wrap` 与 `.profile-popover` 的层级本轮才压回 token 层，历史上是硬编码 70/55。
- 证据截图里的工具行 `notes.txt` 呈警示红：fixture 让 mock 去 `read` 一个不存在的文件，宿主回 `PATH_NOT_FOUND`（会话日志 `seq 13`），`ToolRow` 对 `failed` 用 `text-red-300`——是既有失败语义，不是样式回归。为了让证据图看着「正常」去改 fixture 会掩盖真实状态，故保留并在此说明。
