# mini-harness Agent Team 融合原型 v10.3 新旧 diff 报告

- 日期：2026-12-29
- 范围：只做参考件替换、结构化 diff、差距清单与切片表更新；**未改产品代码、未建分支、未合并**。
- 基准视口：Chromium headless 1440×900；同时做了静态源码 diff 与逐区块 DOM / computed style 比对。
- 证据目录：`./evidence/`；截图目录：`./screenshots/{old,new}/`。

## 0. 参考件替换与哈希（交付项 1）

### 存放位置

- 固定目录（共享盘）：`/home/trae/prototypes/mini-harness-agent-team-v10.3/`
- 替换后的参考件：`/home/trae/prototypes/mini-harness-agent-team-v10.3/mini-harness Agent Team 融合原型 v10.3.html`
- 旧版备份：`/home/trae/prototypes/mini-harness-agent-team-v10.3/backup/mini-harness Agent Team 融合原型 v10.3.html`

### 旧版来源说明（重要）

在 `/home/trae` 与 `/workspace` 全量检索同名旧版 v10.3 未发现第二个同名文件（`find /home/trae /workspace -iname '*v10.3*'` 仅命中本次上传件与 `qa-evidence-v10.3-20261229` 目录）。可恢复的旧 v10.3 基线为仓库归档件：

- 仓库路径：`docs/prototype-agent-team-schedule-2026-12-24.html`（`origin/exp/agent-team-0.1.5`，提交 `#223 / 914d15db`，R-UI-19 入库）
- 该文件含 `v10.3：批注修正` 样式段，S1–S9a 各 PR 引用的尺寸/类名均与它一致，故以其作为旧版基线备份并做 diff。
- 若团队另有单独的旧 v10.3 快照，请提供路径，可回填后重跑 `evidence/proto.diff`。

### 新旧哈希与大小（实测）

| 版本 | 路径/来源 | 大小（bytes） | 行数 | SHA-256 |
|---|---|---:|---:|---|
| 旧版 v10.3（归档基线） | 备份件 `backup/mini-harness Agent Team 融合原型 v10.3.html` | 464,276 | 6,961 | `b90cb93ca808bcaef9c80a87e7fb9b71d42b672a442693a4582b6e09ce7f3d3b` |
| 新版 v10.3（本次上传） | 固定目录参考件 `mini-harness Agent Team 融合原型 v10.3.html` | 552,201 | 8,283 | `d43729099cae419bf0ed560fc22917cc16c106d5c5ade99b438bddf61bdda3f0` |

- 源码 diff：`git diff --no-index --numstat` = **+1462 / -140 行**；字节数 +87,925（+18.9%）。
- 详细 unified diff：`./evidence/proto.diff`。

## 1. 方法与证据口径

1. **静态比对**：比较两份单文件 HTML 的 `<style>` 规则、顶层函数与数据常量、unified diff；可精确到选择器/类名/变量。
2. **DOM / computed style**：Playwright 打开 `file://` 两版，逐个状态执行点击并采集：
   - 关键区域 `getBoundingClientRect()`（位置/宽高）
   - `getComputedStyle()`（font-size / line-height / padding / border-radius / max-width 等）
   - 元素计数（按钮/子元素/滚动容器等）与区域 `innerText`
   - 完整快照：`./evidence/states-old-new.json`、`./evidence/menus-settings-old-new.json`、`./evidence/taskchat-old-new.json`
3. **截图对照**：同一 1440×900 视口、同一交互序列下截图；用 PIL 计算像素差异与 bbox，结果见 `./evidence/pixel-diff.txt`。
4. **实现核对**：只读检查 `shell/src` 与 GitHub PR/分支状态（`gh pr view`、`git diff`），未写产品代码。

## 2. 结构化 diff（按区块）

> 标记说明：**新增**=新原型出现旧原型没有的元素/行为；**删除/取消**=旧原型有、新原型移除；**改口径**=语义/文案/尺寸/状态变化；**不变**=结构/文案/尺寸/状态一致。

### 2.1 侧栏

| 项 | 旧原型 | 新原型 | 判定 |
|---|---|---|---|
| 侧栏 DOM / 文案 / 尺寸 | `.sidebar` 264px、`side-topbar`、`new-session`、工作区/会话列表、底部环境块 | 完全一致；`#sidebar` innerHTML 长度两版均为 8874 | 不变 |
| 侧栏折叠态 | 折叠后侧栏 0px，主区出现展开钮 | 一致 | 不变 |
| 与 S1 关系 | — | 旧→新无差异；已合 `#255` 的 S1 不需要因本次改版返工 | 不变 |

证据：`./screenshots/old/default.png` vs `./screenshots/new/default.png`；侧栏区域无内容 diff（仅约 200px 抗锯齿/状态点呼吸差异）。

### 2.2 顶栏

| 项 | 旧原型 | 新原型 | 判定 |
|---|---|---|---|
| `.vh` 高度 / padding / gap | 52px / 13px 18px 9px / 14px | 完全一致 | 不变 |
| 标题 `.vh-title` | 14px / 600 | 一致 | 不变 |
| 右侧按钮（侧栏切换 ≡、右栏切换） | 与旧一致 | 一致 | 不变 |
| 与 S4 关系 | — | S4（PR `#259`）口径仍匹配新原型；顶栏无新增元素 | 不变 |

### 2.3 三栏与全局宽度

| 项 | 旧原型 | 新原型 | 证据 |
|---|---|---|---|
| `.app` 常规宽度变量 | `--conv-w: 760px`、`--composer-w: 740px` | **723px / 755px** | CSS 规则 diff |
| `.app.side-collapsed:not(.rail-open)` | 无单独覆盖（沿用主区宽度） | **新增** `--conv-w: 831px; --composer-w: 868px` | CSS diff |
| 右栏最小宽度（JS） | `COL_RAIL_MIN = 360` | **280** | 源码行 diff |
| 其余夹取/默认 | 侧栏 264（224–380）、右栏 424（380–760）、中栏最小 480、日程右栏 620 | 一致 | CSS + JS |
| 1440 默认（右栏开）实测 | 侧栏 264 / 主区 752 / 右栏 424；`.conv-inner` 704（max 760）；`.composer` 704（max 740） | 三栏 rect 一致；`.conv-inner` max-width 760→**723**；`.composer` max-width 740→**755** | `states-old-new.json` |
| 侧栏折叠 + 右栏开实测 | `.conv-inner` 760×；`.composer` 740× | `.conv-inner` **723×**；`.composer` **755×** | `states-old-new.json` |
| 依赖变量联动 | `.ctx-pop` / `.jump-bottom` 使用固定值 | `.ctx-pop` 改算 `--composer-w`；`.jump-bottom` 用 `--conv-w` | CSS diff |
| 任务页签右栏 | 560px（头像/任务 rail） | 560px 不变；新增公共 `.rail-head` 52px 包裹 | 实测 |
| 日程右栏 | 620px | 620px 不变；`sw-topbar` 42px、`sw-body` 806px 不变 | 实测 |

> 与已实现/在审切片冲突：S3（PR `#258`）当前写入 `RAIL_MIN=360`，且未引入 `--conv-w/--composer-w`。详见 §3。

### 2.4 消息动作 / 折叠（含时间轴、消息编辑、Composer 输入区）

#### A. 回合折叠与过程轨迹

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 折叠头 `.disc-head` | 12px / line-height 20px / padding 3px 0 | **13.5px / 21px / 2px 0**，颜色层级上调 |
| 折叠态标题 | `已完成分析，已读取文件等` | **`已完成，用时 3.8 秒`**（`traceTurnTitle` + `fmtDurationCn`；运行态为 `正在执行命令/探索…` 语义标题 + `.disc-head.is-running` 渐变 shimmer 动画） |
| 展开结构 | 单层 `.proc-line` + `.p-ico` 扁平列表（`⌘/◌/$` 字符图标） | **新增** `.tr-round` 轮次分组（默认 3 轮）、`.tr-round-head`（可折叠）、`.tr-round-body`；长轮次 `.tr-round-body.is-long` **max-height 315px** 内部滚动（`tr-scroll-inner`）；`.tr-item` 网格 `18px 1fr 8px`、最小高 20px；`.tr-ico` 18×18（无边框/底色，15px SVG 图标，stroke 1.55）；`.tr-rail` 1px 竖线；`.proc-line` 12.5px/20px；`.proc-detail` 卡片（网页 URL / 命令退出码 / 键值 / 正文） |
| 数据量 | 默认 trace 5 步 / 扁平列表 | 默认 trace **3 轮 / 23 步**；新增 `foldDoneTurns(s)`（回合完成自动折回）；新增默认运行中示例会话 `s2`（shimmer 展示） |
| 过程数据模型 | `trace` 扁平 step 数组 | 新增 `rounds`（步骤归轮）、`traceTurnTitle`、`traceRoundSummary`、`traceRunningTitle`、`traceText` 等 16 个 helper |

证据：`./screenshots/old/traceExpanded.png` vs `./screenshots/new/traceExpanded.png`；`states-old-new.json` 中 `trRounds: 0→3`、`trLong: 0→1`、`trScrollInner: 0→1`。

#### B. 消息动作与用户消息编辑

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 用户消息动作 | copy + 重试（2 个） | **copy + 引用 + 编辑**（团队会话显示引用；3 个） |
| 助手消息动作 | copy + 重试（2 个） | 普通会话保留 copy + 重试；**团队/成员会话取消重试，改为 copy + 引用** |
| 默认页动作计数 | 10 个 `.msg-action`；`quote=0 / edit=0 / retry=5` | 11 个；**`quote=5 / edit=1 / retry=0`** |
| 动作与卡片顺序 | 胶囊/卡片/工件在前，动作在后 | 新增 `.msg-extras`（默认 4 处）包裹胶囊/卡片/工件，动作行与扩展内容拆开且动作在前 |
| 用户消息编辑 | 无 | **新增** 内联 `.user-edit`（max-width 576px=78%，textarea min-height 62px，字号 13/20，取消/保存）；编辑草稿按消息存 `_editing` |
| 用户气泡 | 常规气泡 | `.user-bubble.peer` 团队对等背景 `rgba(124,154,232,.18)` |

证据：`./screenshots/old/default.png` vs `./screenshots/new/default.png`；`states-old-new.json` counts。

#### C. 会话时间轴（新增）

- 新增 `.conv-timeline`：固定左侧 `left:16px; top:70px; width:40px; height:600px`（仅侧栏折叠且主区左侧留白足够时显示，右栏开启的 1440 默认态隐藏：rect 0×0）。
- 默认 5 个刻度 `.conv-tl-tick`（基础 8×2px，悬停放大 10.8/12.6/15.6px，按事件类型着色）；悬停显示 `.tl-preview`（280px 宽，含角色/时间/摘要/胶囊）；点击滚动/定位，滚动时同步高亮；`tick`/`preview` 数据由会话消息与 trace 推导。
- 证据：`./screenshots/new/sidebarCollapsed.png`（时间轴可见，rect x16 y70 w40 h600）；旧版无 `.conv-timeline`。

#### D. Composer 输入区（随消息区一并变化）

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 权限 chip 文案 | `workspace-write + auto`（原始双轴） | **`工作区内修改`**（友好名；title/aria 里保留 `workspace-write + auto`）；新增 `permNameOf()` 四态：`仅可查看` / `工作区内修改` / `工作区内修改 · 逐次确认` / `完全权限` |
| 权限菜单 | 5 项：`read-only + ask`、`workspace-write + auto ✓`、`workspace-write + ask`、`▶ 试跑测试命令`、`▶ 模拟 exit_plan_mode` + 源码事实注记；320×337 | **3 项**：`仅可查看 read-only+ask` / `工作区内修改 workspace-write+auto ✓` / `完全权限 danger-full-access+auto`，每项带说明；320×**178**；删除两个演示动作与源码事实注记 |
| 模型菜单 | 5 个模型，每项带档位副标题（`高智能档 · deepseek/deepseek-v4-pro` 等）；291×448 | 模型名 + 选中态；**删除副标题/档位文案**；291×**340**；思考强度/团队协作项保留 |
| `+` 菜单 | 238px 宽 3 项：`插入到输入框 / 引用工作区文件 / 插入 @ 引用 / 插入 / 指令`（旧菜单为 3 个 `.fm-item`） | **704px 全宽（与 composer 同宽）**、9 个 `.fm-row`、2 组：`添加`（文件、示例附件、添加 2 个示例附件、目标、计划、反馈）+ `指令`（压缩、权限、模型、下载日志）；高 402px、圆角 12px；技能分组随启用技能动态出现；`/` 触发同一菜单并支持技能 |
| 排队消息（steer） | 无 | **新增** `.composer-steer`：默认可见 `排队 1 条 · 下轮自动发送 验收前先让小林把同步回归结果贴出来…`，右侧 3 个图标按钮（上移/编辑/移除）；提交时进入 `_steerQueue`，下轮自动发送 |
| 引用/附件/目标/计划/反馈 | 无 | 新增 `.composer-quote`（引用条）、附件 chips（图片缩略/文件 150px 截断）、`.goal-bar`/`.plan-bar`、目标/反馈弹窗（`modal-session-goal` / `modal-session-feedback`） |
| 尺寸/样式 | `.composer` max-width 740px；`.send-btn` 28×28 **50% 圆形**；`.c-plus` 27×27 带 1px 边框 | max-width **755px**；send 28×28 **圆角 9px**；`.c-plus` 27×27 **border:none / 圆角 8px** |
| 输入草稿 | 仅当前渲染内存 | 按 session/task key 持久化 `_draft`（切会话/切任务恢复）；`Enter` 发送、`Shift+Enter` 换行 |
| 新功能文案 | — | 命令：`压缩`/`权限`/`模型`/`下载日志`；对话菜单新增 `/feedback`；技能菜单插入 `/<skill-name>` |

证据：`./screenshots/new/composerPlus.png`、`permMenu.png`、`modelMenu.png`；`menus-settings-old-new.json`。

### 2.5 概览浮层

| 项 | 旧原型 | 新原型 | 判定 |
|---|---|---|---|
| `#briefPop` 尺寸/位置 | 330×439 @ (678,64) | 完全一致 | 不变 |
| 内容/文案/交互 | 环境 `统一工作台 MVP · ~/work/develop/mini-harness`；团队任务 6 + `查看全部 6 项 ›`；子智能体 3（小林/小周/小何） | `innerText` 完全一致（逐字符） | 不变 |
| DOM/状态逻辑 | `briefPopOpen` / `pinBrief` / 点击任务进任务会话 | 一致 | 不变 |
| 备注 | 旧/新截图差异来自背景主区与右栏变化，浮层本体无 diff | — | 不变 |

> S4 只提供顶栏入口按钮、把元信息放 `sr-only` 等 S6 接线；**S6 仍必须做**，且新原型未改变 S6 的内容口径。

### 2.6 右栏

#### A. 右栏公共头与动作区（新增/改口径）

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 结构 | 直接 `.rail-tabs`（52px）+ `.rail-actions` 独立定位 | **新增 `.rail-head`**（height 52px，padding `0 8px 0 10px`，下边框），内部 `.rail-tabs` + `.rail-actions`；`.rail-tabs` 宽度 423→**302**，支持滚轮横向滚动、隐藏滚动条、左侧 sticky 切换钮 |
| 操作按钮 | `.rail-actions` 2 个图标按钮，rect 68×28 @ y12 | **3 个**（`+` 从页签条移入动作区），rect **100×52** @ y0；`+`、`⤢`、`×` |
| 影响范围 | — | 团队右栏（424）、任务右栏（560）、日程右栏（620）均套用 `.rail-head` 52px；日程内部 `sw-topbar`（42）与内容不变 |

证据：`states-old-new.json` 中 `railHeads: 0→1`、`railActions: 2→3`、rect；`./screenshots/new/railFiles.png`、`railTasks.png`。

#### B. 团队信息卡

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 标题副文案 | `核心链路联调与验收` | **删除** |
| 说明行 `.ts-note` | `sandbox=workspace-write 内写直接放行；越界写由围栏直接 DENIED 拒写（不弹卡）；只有 exit_plan_mode 仍问人。` | **删除** |
| Lead 用量 | `Lead 用量 28.4k tok` 进度条 | **删除** |
| 保留项 | 3 实例 · 2 在跑 / 模型 tiering / 权限双轴 / approval 轴（auto 免问、ask 每次问）/ 模型列表+强度 / 任务 6（本队/本项目/看板） | 一致 |
| 计数证据 | `teamSubname=1, tsNote=1, leadUsage=1` | `0, 0, 0` |

#### C. 任务子会话

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 标题区 | `.ts-head` 105px | `.ts-head.ts-head-chat`（border-bottom:0，padding-bottom:6px；实测 102px） |
| 消息路由行 | 无 | **新增** `.task-route-row` / `.task-route`：每条消息上方显示 `团队助理 → 小何` / `小何 → 团队助理`（10.5px，助手/用户左右对齐）；默认打开的任务聊天有 2 条路由行 |
| 消息底部动作 | 无 | **新增** `.task-msg-foot` + `.msg-actions`：copy；当消息方向 `r.to === '你'` 且 assistant 时显示引用按钮（`data-task-ma="quote"`）；默认停止任务示例 0 个引用（方向不满足），另 0 引用是条件正确 |
| 用户气泡 | 普通 | `.user-bubble.peer` 背景 `rgba(124,154,232,.18)`（实测 1 处） |
| 底部输入区 | 停止态任务**无 composer**（rect null） | **始终提供** `.task-composer`（399×109 @ x1029 y779，圆角 15px，padding 11px 12px 8px），meta 行 `deepseek-v4-flash · 待处理`，支持引用条与草稿；`.task-chat-scroll` 561→555px |
| 交互入口 | `data-card-session` 等 | 新增 `data-tcard-chat`、`openTaskSessionTab`、`taskMsgRouteHtml`、`taskMsgFootHtml`、`taskRouteInfo`、`taskChatMemberName` |

证据：`./screenshots/old/taskChatOpened.png` vs `./screenshots/new/taskChatOpened.png`；`taskchat-old-new.json`（chat HTML 442→1337 字符）。

### 2.7 日程面板（S8a 区域）

| 项 | 旧原型 | 新原型 | 判定 |
|---|---|---|---|
| 右栏日程面板 DOM / 文案 / 视图 | 矩阵/日历/甘特/表格/看板、个人/团队/全部、收件箱(2)、↶ + ⋯、`sw-topbar` 42px、`sw-body` 806px | `innerText` 与 DOM 结构逐字符一致；右栏像素区域 **0 像素变化** | 不变 |
| 新建节点弹窗 | 460×347；字段/文案/按钮 | 一致（`newNode` 截图 diff 仅背景 359px） | 不变 |
| 更多菜单 | `撤销/导入/导出/新建项目/阶段管理/设置/切换主题/顺延逾期项` | 一致 | 不变 |
| 日程专用 CSS / 函数 | — | 无新增/修改 `.sw-*` / `.cal-*` / 日程函数（仅 `scheduleMemberInboxPump` 等测试选择器跟随 `.rail-head` 变更，以及演示路径 `/Users/you`→`/Users/vincento`） | 不变（仅公共头/路径） |
| 公共影响 | — | `.rail-head` 52px、全局 `COL_RAIL_MIN 280` 作用于右栏容器，日程内容坐标不变（rail 620，`swTopbar` y52） | 关联改口径，不影响 S8a 内容 |

证据：`./screenshots/old/schedule.png` / `scheduleMore.png` / `newNode.png` / `scheduleCalendar.png` 与 new 对应图；右栏 x≥820 像素 diff = 0；像素差 0.03% 仅在侧栏/主区 180–389px。

### 2.8 日程助手（S9a 区域）

| 项 | 旧原型 | 新原型 | 判定 |
|---|---|---|---|
| 主区日程助手对话/工具条/建议/同步标记 | 旧版全部元素 | `#main` 日程视图文本与旧版完全一致；无日程助手专属 CSS/函数改动；像素差 0.03% 仅侧栏/主区边缘（非助手区域） | 不变 |
| 与 S9a 关系 | — | 新原型不改变日程助手 UI/交互口径；S9a 已合 `#261`，无需返工 | 不变 |

### 2.9 设置

| 项 | 旧原型 | 新原型 |
|---|---|---|
| 弹窗与页签 | 4 页签：模型服务 / 默认工作目录 / 审批与沙箱 / 技能；`#modalBox` 900px；内容区 684px + 导航 216px | 页签与外框不变；默认工作目录/审批与沙箱页 **像素 diff 0** |
| 模型服务列表 | 3 家 provider；自定义端点模型 `deepseek-v4.1-flash-1214` | 自定义端点展示名 `DeepSeek-V4.1-Flash-1214-antdigital`（新增 `displayName` 优先于 model；模型菜单/列表共用展示名）；默认页 diff 400px 仅该行 |
| 自定义模型编辑 | **旧：列表内联卡片编辑**（`stg-card` padding 13px 16px 圆角 12，卡内字段 名称/默认模型/服务地址/API密钥/取消/保存；内容区仍 684px + 左侧导航可见） | **新：整页式子页面 `.stg-panel.is-editor`**（隐藏左侧导航，内容区 684→**900px**，x486→x270，`.stg-ed-body` 848×559，`.stg-ed-foot` 848×59；标题 16px/600；输入高 38px 圆角 9px；实测 5 个字段区、15 个输入/选择控件、3 个底部按钮） |
| 自定义模型字段 | 5 个基础字段 | 新增/扩展：`* API 格式`（OpenAI Chat Completions / OpenAI Responses / Anthropic Messages）、`* 自定义请求地址` + `完整 URL` 开关 + 实际请求地址预览、`* API 密钥`（显隐）、`* 模型 ID`（候选下拉：DeepSeek-V4.1-Flash-1214 / V4-Pro / deepseek-flash / qwen/qwen4-35b-a3b:tee / GLM-4.6 / happywan-prime1）、`模型展示名称`（64 字符计数）、`高级配置`（模型系列 6 项、上下文输入 128k/256k/512k/1M、输出 4k/16k/32k/128k、图片输入支持/不支持、思考模式参数名 + 可选值 chips 默认/关闭、采样 Temperature/Top P/Top K）；底部 `重置 / 直接保存 / 测试并保存`（新建为 `测试并添加`） |
| 连通性测试 | 无 | 新增真实请求探测（消耗少量 Token）；成功/失败态提示，失败示例原文 `Model not allowed (Model Provider Error Code: model_not_allowed)`；保存按钮 pending 状态 |
| 技能页签 | 1 张技能卡 | **新增** 第 2 张 `agentero-workflow`（layer 用户、enabled，源 `~/.agents/skills/agentero-workflow/SKILL.md`，描述：Workflow-first 技能：用户分享工作流后自动整理为可复用 skill，并按流程推进执行。）；技能列表驱动 `+` 菜单/斜杠菜单的技能插入；像素 diff 4.77% |
| 验证/文案 | — | 新增校验：名称必填、请求地址必填、密钥必填、模型 ID 必填；展示名 64 字符上限；切页/取消保持确认 |

证据：`./screenshots/old/settings.png` / `providersEdit.png` / `providersNew.png` / `08-settings-skills.png` 与 new 对应图；`menus-settings-old-new.json`。

### 2.10 数据 / 元信息变化（非产品 UI 契约）

- 文档标题去掉 `· R-UI-19`；删除 `prototype-version` / `prototype-scope` meta 与入库注记注释，改为 `R-UI-32..64 批注更新（2026-12-29）` 说明。
- 演示路径 `/Users/you` → `/Users/vincento`（新建节点路径、技能源路径）；项目名/任务数据不变。
- `DEFAULT_STD_TRACE` 由 5 步扩到 23 步/3 轮；`ordinarySessions` 新增运行中示例 `s2`；`STG_SKILLS` 1→2；`STG_PRESETS` 增加 provider/model 展示字段与高级能力元数据。
- 静态统计：顶层函数 188→234（**新增 46、修改 29**；涉及时间轴、引用/附件/steer/目标/计划/反馈、内联编辑、自定义模型编辑、技能菜单等）；CSS 选择器 917→1110（**新增 199、修改 22、删除 6**，删除项为旧过程列表/图标相关规则，如 `.p-ico` 等）。

## 3. 与已实现部分的冲突口径与建议（交付项 5，不擅自改实现）

| # | 冲突点 | 新原型口径（证据） | 已实现 / 在审实现（证据） | 建议 |
|---|---|---|---|---|
| C1 | **权限显示与模式语义** | `工作区内修改` = `workspace-write + auto`；仅可查看=`read-only+ask`；完全权限=`danger-full-access+auto`；`permNameOf` 四态含 `工作区内修改 · 逐次确认`（`workspace-write+ask`） | `shell/src/core/permission.ts`：`PERMISSION_MODE_LABEL` 为 `只读/工作区可写/完全访问`；`PRESET_AXES.standard = workspace-write + ask`（默认审批策略是 ask，不是 auto）；Composer 测试断言旧中文标签；在审 PR `#230` 使用原始 `workspace-write + auto` 文案 | 分两层处理：S5b 只做**展示层映射**（沿用友好名 + title 保留双轴；不静默改 `PRESET_AXES` 语义）；默认审批策略 `standard=ask vs auto` 属权限语义变更，建议提交 L2/L3 拍板；同步更新 Composer 测试断言；与 `#230` 协调避免双口径 |
| C2 | **右栏最小宽度** | `COL_RAIL_MIN = 280`；`--conv-w:723 / --composer-w:755`（折叠 831/868） | 在审 S3（PR `#258`，commit `1174afbd`）把 `RAIL_MIN` 改为 `360`，无 `--conv-w/--composer-w` 变量 | 合并前更新 `#258`：`RAIL_MIN=280`；`--conv-w/--composer-w` 建议放入 S3 或 S3+S5b 明确归属；其余默认 264/424、`MAIN_MIN=480` 与新原型一致，保留 |
| C3 | **Composer 旧改版与新版冲突** | 新：中文权限名、`+` 无边框 8px、send 圆角 9px、composer max 755、`+` 菜单全宽 9 行含技能、新增 steer/quote/附件等 | 在审 PR `#230`（`S4 Composer 与底栏按 R-UI-19`）仍是旧口径：原始双轴文案、圆形按钮、旧 3 项菜单、740 宽；且真实壳有工作区切换 chip，而新原型 `+` 菜单未列工作区入口 | 不建议按旧口径合并 `#230`；建议关闭/重开或 rebase 为 **S5b** 并吸收新口径；保留真实壳已有工作区切换能力（放进 `+` 菜单“工作区”或在底部保留 chip，属体验取舍需确认） |
| C4 | **右栏页签模型** | 新原型页签：团队 / 文件 / 任务 / 日程，并新增团队信息卡与任务子会话 | 当前 `shell/src/components/RightRail.tsx`：文件 / 变更 / 工件 / 工具 / 日程（真实功能页签）；团队与任务子会话是原型新增交互 | S7 不要把真实“变更/工件/工具”直接替换掉；建议在保留真实页签的前提下增补“团队/任务”页签或做映射；需团队助理/用户确认栏位优先级 |
| C5 | **设置-模型服务契约** | 新增 API 格式、完整 URL、模型展示名、高级配置（系列/上下文/图片/思考参数/采样）、连通性测试、保存前探测 | `shell/src/runtime/types.ts` 的 `ProviderView/ProviderInput` 仅含 `mode/preset/base_url/model/token/proxy`；运行时无 apiFormat/displayName/高级参数/测试接口；`ProviderForm` 为内联表单 | 先补宿主/协议契约与迁移（新增字段可选、旧数据兼容、连通性探测端点）再实施 S10a；不要先做“只有 UI 不落库”的假字段；需架构规划师确认协议变更是否允许（协议版本当前为 1） |
| C6 | **消息动作与既有溯源能力** | 新：copy/quote/edit，团队会话无重试；未展示跳到事件/token/时间 | 现有 `MessageActions.tsx`：copy + jump（跳事件）+ tokens/time（外部溯源动作）；无 quote/edit/retry | 保留现有溯源动作（真实产品能力，不因原型未画而删除）；新增 quote/edit/retry 按团队/普通会话规则，位置与 `.msg-extras` 分离；需确认 `msg-actions` 是否允许超 3 个按钮 |
| C7 | **团队信息字段被删** | 新原型删除团队副标题、说明行、`Lead 用量 28.4k tok` | 当前壳的团队右栏尚未对齐到原型结构（仍为旧页签模型）；无逐字段实现可冲突，但若已有用量展示需确认是否保留真实用量入口 | S7 对齐时不要把“用量”从真实产品移除，可迁到用量页/概览浮层；建议在 S7 任务书注明“仅原型示意精简，真实用量入口保留” |
| C8 | **日程面板/助手** | 新原型日程面板/日程助手内容、交互、尺寸均无变化 | S8a（`#260`）/S9a（`#261`）已按旧口径合并；`#260` 独立验收记录存在 2 条检查器相关失败用例（`inbox-item-R1` 超时、`task` 类型“按块时长填入” 400），与本次原型替换无关 | 新原型不要求返工 S8a/S9a；S8b/S9b 继续按原计划；建议复验上述 2 条既有 QA 失败项，避免与 S8b/S9b 混淆 |

### 已合入状态核对（与任务描述差异）

只读核对 GitHub PR 与 `origin/exp/agent-team-0.1.5`：

| 切片 | PR / 提交 | 实测状态 | 说明 |
|---|---|---|---|
| S1 左侧栏壳层 | `#255` / `a8ebe169`、`06e2785` | **已合入 exp** | 新原型侧栏无变化，仍对齐 |
| S2 左栏折叠与主区展开钮 | `#257` / `54cd4a44` | **OPEN（未合入）** | 差 S1 依赖；新原型新增折叠态 831/868 宽度需补齐 |
| S3 三栏几何 | `#258` / `1174afbd` | **OPEN（未合入）** | 与新原型 `RAIL_MIN=280`、723/755 冲突，需改口径后合 |
| S4 主会话顶栏 52px | `#259` / `fa694f04` | **OPEN（未合入）** | 新原型顶栏无变化；依赖 S6 接住 meta |
| S8a 日程面板 UI | `#260` / `2eb14e89` | **已合入 exp** | 新原型日程面板无变化 |
| S9a 日程助手 UI | `#261` / `1d6c1b81` | **已合入 exp** | 新原型日程助手无变化 |

> 任务描述称 S1–S4/S8a/S9a 均已合入；实测 S2/S3/S4 仍为 OPEN draft PR。未做任何合并/分支动作，仅报告供团队助理决策。

## 4. 证据索引

| 文件 | 用途 |
|---|---|
| `./evidence/sha256.txt` | 新旧哈希/大小/行数/来源 |
| `./evidence/proto.diff` | 2,305 行完整 unified diff |
| `./evidence/states-old-new.json` | 12 个状态（默认、折叠、概览、日程、日程菜单/新建/日历、设置、轨迹展开、右栏文件/任务）的 DOM 计数/rect/computed style/文本 |
| `./evidence/menus-settings-old-new.json` | Composer `+`/权限/模型菜单、设置自定义模型编辑/新建、任务右栏 |
| `./evidence/taskchat-old-new.json` | 任务子会话打开后的路由/底部动作/composer |
| `./evidence/pixel-diff.txt` | 24 组截图逐像素差异与 bbox |
| `./screenshots/old/*.png`、`./screenshots/new/*.png` | 同视口同交互对照截图 |

关键截图对照（old → new）：

### 5.1 默认三栏 / 消息动作

| 旧版 | 新版 |
|---|---|
| ![old default](./screenshots/old/default.png) | ![new default](./screenshots/new/default.png) |

### 5.2 轨迹展开（消息折叠/轮次轨迹）

| 旧版 | 新版 |
|---|---|
| ![old trace](./screenshots/old/traceExpanded.png) | ![new trace](./screenshots/new/traceExpanded.png) |

### 5.3 概览浮层（本体无变化）

| 旧版 | 新版 |
|---|---|
| ![old brief](./screenshots/old/briefPopover.png) | ![new brief](./screenshots/new/briefPopover.png) |

### 5.4 日程面板 / 日程助手（无变化）

| 旧版 | 新版 |
|---|---|
| ![old schedule](./screenshots/old/schedule.png) | ![new schedule](./screenshots/new/schedule.png) |

### 5.5 设置：自定义模型编辑（内联卡 → 整页子页）

| 旧版 | 新版 |
|---|---|
| ![old provider edit](./screenshots/old/providersEdit.png) | ![new provider edit](./screenshots/new/providersEdit.png) |

### 5.6 设置：技能页（新增 agentero-workflow）

| 旧版 | 新版 |
|---|---|
| ![old skills](./screenshots/old/08-settings-skills.png) | ![new skills](./screenshots/new/08-settings-skills.png) |

### 5.7 任务子会话（路由行 / 底部动作 / 常驻 Composer）

| 旧版 | 新版 |
|---|---|
| ![old task chat](./screenshots/old/taskChatOpened.png) | ![new task chat](./screenshots/new/taskChatOpened.png) |

### 5.8 Composer 菜单（`+` / 权限 / 模型）

| 状态 | 旧版 | 新版 |
|---|---|---|
| `+` 菜单 | ![old plus](./screenshots/old/composerPlus.png) | ![new plus](./screenshots/new/composerPlus.png) |
| 权限菜单 | ![old perm](./screenshots/old/permMenu.png) | ![new perm](./screenshots/new/permMenu.png) |
| 模型菜单 | ![old model](./screenshots/old/modelMenu.png) | ![new model](./screenshots/new/modelMenu.png) |
