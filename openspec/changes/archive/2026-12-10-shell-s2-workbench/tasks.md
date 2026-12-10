# Tasks

壳测试三层（vitest core/runtime、组件 RTL、Playwright E2E）；**不新增 Python 缝、不改 `src/`**。顺序：纯投影 → 组件 → 右栏 → E2E。每条判据先红后绿；一次提交只覆盖同一 seam 上相邻的 1–2 个 task。

## 1. Todo 计划条

- [x] 1.1 判据：durable `todo/updated` 整表替换不合并；`turn/start` 清空；`session/projection` 帧被忽略；回放/刷新零 `GET /projections/todos` 请求；空表隐藏；计数零段省略（vitest，`shell/tests/core/todos.test.ts`）
- [x] 1.2 实现 `core/todos.ts` 与 store 的 `todos`（只接 durable 事件），到 1.1 绿
- [x] 1.3 判据：`TodoDock` 折叠头与逐项渲染；`pending/in_progress/completed` 分别有空心环/旋转/实心勾的 `aria-label` 与字重、muted 差异；无绿色勾、无删除线；空表不占 DOM（RTL）
- [x] 1.4 实现 `TodoDock.tsx` 与 composer 上方挂载，到 1.3 绿

## 2. Goal 目标区与轮次

- [x] 2.1 判据：最后一条 `goal/updated` 决定快照（缺 `goal` 键 / `null` 清除）；`source.kind=="goal"` 的 `round` 生成 `[轮 n/cap]`，`cap` 取同 `revision` 快照的 `max_rounds`；`revision` 不参与轮次；`paused`/`round-limit`/`model-reported`/`complete` 四类横幅文案；无「停滞」分支（vitest，`shell/tests/core/goals.test.ts`）
- [x] 2.2 实现 `core/goals.ts` 与 store 的 `goal`，到 2.1 绿
- [x] 2.3 判据：`GoalSummary` 显示 objective/phase/n-cap 且可折叠；`TurnRoundDivider` 在轮首插入；goal 轮无用户气泡、无 `<goal_round>` 原文；`GoalBanner` 只在轮末终态出现；清除目标后全部消失（RTL）
- [x] 2.4 实现 `GoalSummary.tsx`、`TurnRoundDivider`、`GoalBanner`，到 2.3 绿

## 3. Diff 与围栏卡

- [x] 3.1 判据：只有完整 `read`（`offset` 缺省/1、无 capped 尾注、无单行截断）写基线，`offset=2` 与超 2000 行读取不作基线；`write` 用 `arguments.content` 作 after；`edit` 按 `replace_all` 语义在基线上替换（`false` 且两处匹配时宿主报 `EDIT_TARGET_AMBIGUOUS`，壳不生成 diff）；路径键做 `./` 归一；行级 `+n −n` 正确；无基线显示「没有读取基线，无法比较」且不产生删除行；同一路径多次编辑按最初 before 与最后 after；`bash` 不生成变更（vitest，`shell/tests/core/files.test.ts`）
- [x] 3.2 实现 `core/files.ts` 与 store 的 `readBaselines`/`fileChanges`，到 3.1 绿
- [x] 3.3 判据：write/edit 工具行内联 `+n −n` 与摘要 Diff（替换既有参数行数假统计并更新旧测试）；「查看变更」独立按钮打开右栏代码变更页；三层视图与选中态；>2000 行截断提示；顶部常驻 bash 盲区提示；以 `session/start.workspace` 为根判定越界，越界只显示路径（RTL，`CodeChangesPanel.test.tsx`）
- [x] 3.4 实现工具行 Diff 展开与 `CodeChangesPanel.tsx`，到 3.3 绿
- [x] 3.5 判据：教学卡来源 = `error/fence` 五码 ∪ `tool/result.outcome` 的 `WRITE_WITHOUT_READ`/`STALE_EDIT`，七条文案逐字相等；`read` 不产生围栏；与同 `tool_call_id` 工具卡共存；`error-row` 数量 0；`path` 缺失回落 `raw_path`（vitest + RTL，`fences.test.ts`）
- [x] 3.6 实现 `core/fences.ts` 与 `FenceCard.tsx`，到 3.5 绿

## 4. 工件、文件浏览与内链

- [x] 4.1 判据：`present/artifact` 生成工件卡（title+path）；点击设置右栏「工件」页；artifacts 请求带 Bearer、路径按 `/` 分段逐段编码（空格/中文/`a/b.md` 都正确）；图片 blob→object URL，同路径复用、卸载 revoke；400/403/404/415 四条逐字文案；415 不渲染源码；HTML/SVG 不注入 innerHTML（vitest runtime + RTL）
- [x] 4.2 实现 `runtime/artifacts.ts`、`core/artifacts.ts`、`ArtifactCard.tsx` 与 store 选中态，到 4.1 绿
- [x] 4.3 判据：read/write/edit/present 卡片的「打开文件」共用文件读取；「文件」页只读、等宽、路径头；无保存/回滚按钮；不存在路径在右栏显示（RTL）
- [x] 4.4 实现 `FileViewer.tsx` 与卡片动作接线，到 4.3 绿
- [x] 4.5 判据：只识别显式 Markdown 链接；相对路径 + `#L10` 打开文件并滚到行；`http(s)` 新标签带 `noopener noreferrer`；`file:`/`javascript:`/`data:` 不可点；裸路径不变链接（vitest + RTL）
- [x] 4.6 实现消息文本的内链解析与点击路由，到 4.5 绿

## 5. `@` 提示与右栏

- [x] 5.1 判据：`@` token 弹说明浮层且零网络请求；Escape/失焦/提交关闭；草稿保留；不做补全（RTL + Playwright）
- [x] 5.2 实现 `SlashHint`（`@` 浮层）与 Composer 接缝，到 5.1 绿
- [x] 5.3 判据：右栏默认折叠、四页签 + 目标摘要条；四类入口自动展开并选中对应页；摘要/chevron 只做行内展开、不开右栏；展开状态与选中页按会话持久化、切换会话不重置；只读回放同样可用（RTL + Playwright）
- [x] 5.4 实现 `RightRail` 页签状态与 `runtime/prefs.ts` 持久化（`stores` 不碰 localStorage），到 5.3 绿

## 6. 回放与门禁

- [x] 6.1 判据：`/history/events` 只读回放同样渲染 Todo/Goal/Diff/围栏/工件/内链，但不发任何写请求、无提交/保存按钮、零投影请求；已结束会话的工件仍可读（Playwright）
- [x] 6.2 实现只读姿态，到 6.1 绿
- [x] 6.3 判据：捕获真实 goal 多轮会话的 durable 帧到 `shell/tests/fixtures/`；对同一帧快照逐项断言 `todos.length`、`[轮 n/cap]` 列表、goals 相位、文件变更路径集合；非法/未知 payload 不崩；HTML payload 按文本；边界扫描全绿（vitest + 源码扫描）
- [x] 6.4 实现 fixtures、快照断言与捕获脚本，到 6.3 绿
- [x] 6.5 判据：Playwright 覆盖 S2 全链路——Todo 计数与空隐藏、Goal 轮次/终态、write/edit Diff、围栏卡、present 工件、内链、`@` 提示、右栏页签与回放；`scripts/shell-gates.sh` 全绿（E2E + 边界扫描）
- [x] 6.6 实现/补齐 E2E 与 shell-gates 文档，到 6.5 绿

## 7. 收尾

- [x] 7.1 真实端点验收（OpenRouter `qwen/qwen4-35b-a3b`：多轮 goal 自动续跑可见、present 工件壳内可读、围栏错误卡；记录 `docs/verification/shell-s2-workbench-real-endpoint.md`）
- [x] 7.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/shell-s2-workbench-uat.md`）
- [x] 7.3 变异测试一轮（记录 `docs/verification/shell-s2-workbench-mutation.md`；至少覆盖 todo 整表替换、轮次取值、无基线 diff、围栏与工具卡共存、工件 415、内链危险协议）
- [x] 7.4 Learning Gate（`docs/lessons.md` L-163，判断类；本轮无可执行项）
