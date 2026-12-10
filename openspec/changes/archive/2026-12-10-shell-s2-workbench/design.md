# shell-s2-workbench：design

## 1. 目标与边界

S2 把壳从「对话」扩到「代理工作台」：Todo 计划条、Goal 目标区与轮次、文件 Diff/围栏卡、工件与文件浏览、正文内链、`@` 路径提示。**预期零 `src/` 改动**：宿主协议 v1 已有全部事实（`todo/updated`、`goal/updated`、`session/projection`、`present/artifact`、`error/fence`、artifacts 端点）。壳只新增投影、组件与测试；若调研发现缺字段，先停人裁，不在本 change 顺手改协议。

## 2. 楼层与接缝

- `core/`（纯 TS，node 可测）：`todos.ts`（durable 事件推进与计数）、`goals.ts`（快照与轮次）、`files.ts`（read 基线缓存 + diff）、`fences.ts`（码到教学文案）、`artifacts.ts`（路径/类型判定）。这些模块不碰 fetch/DOM。
- `runtime/`：artifacts 读取（`GET /api/sessions/{id}/artifacts/{path}`，带 Bearer、AbortController、错误映射 400/403/404/415）、图片 blob → object URL 的创建与回收；`prefs.ts` 独占 localStorage（右栏展开态与选中页）。
- `components/`：`TodoDock`、`GoalSummary`、`TurnRoundDivider`、`GoalBanner`、`CodeChangesPanel`、`FileViewer`、`ArtifactCard`、`FenceCard`、`SlashHint`（`@` 浮层）；`RightRail` 增四个页签。
- `stores/`：按会话保存 `todos`、`goal`、`readBaselines`、`rightRailTab`/`rightRailOpen`（内存）、`activeArtifact`、`activeFile`、`diffSelection`；持久化一律经 `runtime/prefs.ts`。

**不新增 Python 缝**；壳仍只走控制面 `/api`，测试三层仍是 vitest core/runtime、组件 RTL、Playwright E2E。

## 3. 数据形状与语义

### 3.1 Todo

- 事件：`todo/updated {items: [{id, text, status}]}`（`status ∈ pending|in_progress|completed`，缺省 `pending`）；整表替换，不合并。
- 唯一源：durable `todo/updated` + `turn/start`（清空）。`session/projection` 帧无 `id`/`seq`，被 `core/events.ts` 判为 ephemeral、`reduce.ts` 丢弃；**不消费它**，也不请求 `GET /projections/todos`（该端点只查活句柄，回放会 404）。
- 语义：计数为 0 的状态段省略；空表整条隐藏；轮作用域以 durable `turn/start` 为界，避免上一轮残余。
- 回放：`/history/events` 的 durable `todo/updated`/`turn/start` 足以重建，刷新零额外请求。

### 3.2 Goal

- 事件：`goal/updated {goal: {id, revision, objective, phase, max_rounds, rounds_started, blocked_reason}} | null`；`phase ∈ active|paused|blocked|complete`；`blocked_reason` 只在 `blocked` 时出现（实现用 `exclude_none`，非 blocked 时字段缺失，壳按 `undefined` 处理）。
- 轮次：`user/message.source = {kind:"goal", goal_id, revision, round}`；`round` 从 1 起，`cap` 取该 `source.revision` 对应快照的 `max_rounds`（找不到回落最新值）。**`turn/start` 不带轮次**，PRD 的「turn/start n/cap」按实际协议修正为本条。
- 派生：`lastGoal` 取最后一条 `goal/updated`；`revision` 只表示控制面编辑版本，不递增轮次。目标轮次的正文是 `<goal_round>…</goal_round>` 块，**不得渲染为用户气泡**，只显示 `[轮 n/cap]`（可附 objective）。
- 终态映射（只认 durable 状态）：
  - `paused` → 「目标已暂停」
  - `blocked` + `code=="round-limit"` → 「已用尽」+ `message`
  - `blocked` + `code=="model-reported"` → 「目标已阻塞」+ `message`
  - `complete` → 「目标已完成」
- `armed` / `stalled` 是进程内状态，不落日志（`stalled` 只解除武装、不写事件），S2 不显示「停滞」横幅；以 durable `phase` / `blocked_reason` 为准（simplified）。

### 3.3 Diff

- before 基线：**只**来自完整读取的成功 `read`（`offset` 缺省或为 1，且结果无 `(Output capped…)` 尾注、无单行截断）；缓存时去掉每行的 `N: ` 前缀。窗口读取、截断读取都不作基线；不从 `bash` 或文件系统猜。
- 路径键：词法归一（去开头 `./`、折叠重复 `/`）；不复制宿主的 realpath/casefold，差异在 spec 已声明。
- write：after = `arguments.content`；edit：after = 在 before 上执行 `old_string → new_string`；`replace_all === true` 才替换全部，否则要求唯一匹配（工具在多次匹配时已返回 `EDIT_TARGET_AMBIGUOUS`，壳不生成 diff）。before 缺失或匹配失败时标记「基线不可用」。
- 行统计：用最长公共子序列的行级 diff；只算 `+`/`-` 行；单文件 >2000 行截断并提示。
- 集合：按 `tool/call` 顺序聚合本轮/本任务的 read/write/edit 路径；同一路径多次编辑以最后一次 after 与最初 before 比较；编辑按路径去重统计文件数。
- **无基线**：显示「没有读取基线，无法比较」，after 全记新增；不编造删除行。
- bash 盲区：代码变更页顶部常驻「bash 修改不计入变更统计」，与围栏教学卡同文案。
- 不看工作区外路径内容：只显示路径字符串。

### 3.4 围栏

- `error/fence {step_id, tool_call_id, code, path, raw_path, detail}`；配对 `tool/result` 先落、`error/fence` 后落。
- 真实 `error/fence.code` 只有 `OUTSIDE_WORKSPACE / SANDBOX_DENIES_WRITE / SANDBOX_UNAVAILABLE / APPROVAL_DENIED / APPROVAL_UNAVAILABLE`；`WRITE_WITHOUT_READ` / `STALE_EDIT` 是 `tool/result.outcome`，**不落 fence**，教学卡来源要把这两类也算上。
- 文案表（逐字）：
  - `OUTSIDE_WORKSPACE` → 「只能读写会话工作区内的路径」
  - `SANDBOX_DENIES_WRITE` → 「当前只读档位不允许写」
  - `SANDBOX_UNAVAILABLE` → 「没有可用的受限执行器」
  - `APPROVAL_DENIED` → 「人拒绝了这次操作」
  - `APPROVAL_UNAVAILABLE` → 「问不到人，按拒绝处理」
  - `WRITE_WITHOUT_READ` → 「先 read 再 write/edit」
  - `STALE_EDIT` → 「文件已变，先重新 read」
- `read` 不判工作区边界（`mutates=False` 直接放行），越界示例必须用 `write`；工具卡与教学卡同时存在；不弹 `error-row` 全局横幅。

### 3.5 工件与文件

- `present/artifact {path, title}`（工作区相对路径）。
- 端点：`GET|HEAD /sessions/{id}/artifacts/{path}`；v1 MIME：文本类 `text/plain`，图片真实 MIME；html/svg 源码；未知扩展名 415（无内容）。
- 壳经控制面拼 `/api/sessions/{id}/artifacts/{path}`，路径按 `/` 分段逐段 `encodeURIComponent`（保留分隔符）。
- 图片：`fetch` → `response.blob()` → `URL.createObjectURL`；同路径复用同一个 URL，组件卸载/切换时 `revokeObjectURL`；**不用 data URI 注入**。
- 文件页：`read`/`write`/`edit`/`present` 卡片共用同一读取函数；只读、无保存/回滚；已结束会话同样可读（宿主从索引取工作区）。
- 错误逐字：400「路径越界」、403「拒绝访问」、404「文件不存在」、415「不支持的类型，在终端打开」；都在右栏内显示。

### 3.6 内链

- 只解析显式 Markdown 链接 token；内联代码/裸路径不处理。
- target 分类：`http(s)` 外链；其它按工作区相对路径；`file:`/`javascript:`/`data:` 拒绝。
- 相对路径带 `#L<number>` 时，文件页渲染后滚动到对应行并高亮。
- 目标不存在：右栏显示「文件不存在」+ 路径。

### 3.7 `@` 提示

- 检测光标前 token：`(?:^|\s)@([^\s]*)$`；显示说明浮层，不请求任何端点，不做补全。
- Escape / 失焦 / 提交关闭；不清空草稿。

### 3.8 右栏

- 页签：文件 / 代码变更 / 工件 / 工具详情；Goal 摘要条在页签上方；默认折叠。
- 自动展开与选页由 store 的内存状态驱动；持久化由 `runtime/prefs.ts` 独占 localStorage（键 `shell:rightRail:<session_id>:<schema>`），`stores` 不直接碰 `localStorage`（壳门禁禁止）。
- 摘要行/chevron 只做行内展开，不打开右栏；右栏只由独立按钮或卡片动作打开。
- S2 不做拖宽/快捷键/抽屉；固定宽度 40%、`min 360 / max 720` 的 CSS 约束与 <1000px 收起留 S3。

## 4. 机制与事件顺序

1. durable `todo/updated` 整表替换 `todos` store；`turn/start` 清空；`session/projection` 帧直接丢弃，不参与竞争。
2. `goal/updated` 更新 `goal` store；任一 goal 轮 `user/message` 在画布插入分隔线；`turn/end` 时若有目标终态则追加横幅。
3. `tool/result(read OK)` 写入 `readBaselines[path]`；`tool/result(write/edit OK)` 生成 `fileChange` 并计算 diff；`bash` 不生成。
4. `error/fence` 生成 `fence` 行，与同 `tool_call_id` 的工具卡并列。
5. `present/artifact` 生成工件卡；点击设置 `rightRailTab="artifact"` 与 `activeArtifact`。
6. 内链点击设置 `rightRailTab="file"`、`activeFile`、`targetLine`；文件面板用同一条 artifacts 读取。

## 5. 测试策略（TDD）

- core 单测：todo 整表替换/计数/轮清空/回放零请求；goal 最后快照/轮次/cap/终态映射/goal 轮不气泡；diff（write/edit/replace_all/窗口读取不作基线/无基线/多次编辑/bash 排除/2000 行截断）；围栏双来源码到文案；路径归一与 MIME 判定。
- 组件 RTL：TodoDock 空表/计数/状态图标（用 `aria-label` 与类名断言形状，不断言具体色值）；GoalSummary/Banner；CodeChangesPanel 三层；FenceCard 与工具卡共存；ArtifactCard 点击；FileViewer 行定位；`@` 浮层；内链危险协议。
- Playwright mock E2E：todo/goal fixture、diff fixture、fence fixture、present fixture、右栏页签与内链。
- 真实端点 fixture：用真实 goal 多轮 session 的 durable 帧做 `shell/tests/fixtures/` 快照（与 S1 的捕获方式一致）。

## 6. 失败与边界

- artifacts 请求失败：右栏局部错误，不阻止流式与 composer。
- 图片 object URL 泄漏：切换/卸载时 revoke；同一路径重复打开复用。
- diff 大文件：按行数上限（例如 2000 行）截断并提示，不冻结 UI。
- 未完成轮：Todo 显示当前值；Goal 进度显示 `rounds_started/max_rounds`；不预先显示下一轮。
- 只读回放：所有 S2 面板同 S1 只读，不出现写操作按钮。

## 7. DSH 对齐（2026-12-10 已复核）

复核结论见 `docs/verification/shell-s2-workbench-dsh-review.md`：仓库内没有 `ui-conversation` / `ui-tool` / `ui-workspace` 的一手文本，凡以 PRD 附录 D 转述为锚的 UI 项一律标 `unverified`，不得写成 `aligned`。

| 能力 | 锚点 | mini 结论 |
|---|---|---|
| TodoDock 位置/空隐藏/计数 | PRD 附录 D 转述（无一手） | unverified（行为按 PRD 实现） |
| Goal 相位与轮次 | `docs/reference/goal-rounds.md`（二手）+ mini 源码 | simplified：只 durable 相位，无 armed/stalled |
| diff 总览→文件→Diff | PRD 附录 D 转述（无一手） | unverified；before 仅客户端缓存（OQ6 ①） |
| 围栏教学卡 | PRD F9 转述（无一手） | unverified；码表按 mini 源码 |
| 工件 Preview / 文件窗 | PRD 附录 D 转述（无一手） | simplified / unverified：无富预览、无文件树 |
| `@` 路径提示 | PRD §3.4 / OQ5（产品决策） | unverified（不做浏览） |
| 右栏拖宽/快捷键 | PRD §4.4 | deferred 到 S3 |

DSH 一手资料接入后，可把 `unverified` 逐条升级；升级前实现按本文件与 spec 的 mini 语义走。
