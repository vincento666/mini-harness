# shell-s2-workbench — UAT 场次手册

**执行者**：独立验证代理（非 S2 实现者）。**判决者**：同一代理独立判决；只有 tty 交互、屏幕观感等真正需要人的场次才升级给人。
**环境**：真实端点 OpenRouter `qwen/qwen4-35b-a3b`；`minihns host --http` + `minihns web`（静态 `shell/dist`）；壳令牌见启动命令。真实端点证据同时记入 `docs/verification/shell-s2-workbench-real-endpoint.md`（会话 `99ebb8ba731e46aa93fc2b90ecd9abc0`）。

**记录规则**：逐场填「观察 / 判决 / 证据」；判决只写 `PASS` / `FAIL` / `BLOCKED`。FAIL 必须写可复现步骤；BLOCKED 必须写缺什么。**此表未填完，change 不得归档、不得合入 main。**

| # | 场次 | 操作 | 预期 | 观察 | 判决 | 证据 |
|---|---|---|---|---|---|---|
| U1 | Todo 空表与计数 | 新建真实会话，发一条需用 `todo` 工具的消息；观察 composer 上方计划条 | 计划条出现；折叠头计数零段省略；展开后 completed 无绿勾/删除线、in_progress 有旋转指示器 | 真实会话最终 `todo/updated` 为 1 完成/1 进行中/1 待办；计划条出现，折叠头逐字「1 完成 · 1 进行中 · 1 待办」，展开 3 条，in_progress 指示器类含 `animate-spin`，completed 无 `line-through`/`text-green`。真实数据未出现零段（三段均非零），零段省略由组件测试「1 完成 · 2 进行中」覆盖。 | PASS | 真实 E2E（临时 `shell/e2e-real/s2-real.spec.ts`，已删）Todo 用例；`shell/tests/components/TodoDock.test.tsx`（零段省略证据来源：组件测试）；durable seq 1439 |
| U2 | Todo 整表替换与轮清空 | 同一会话再发一条消息（或让模型再次 `todo`） | 计划条只反映最新 `todo/updated`；新 `turn/start` 后若模型未更新则隐藏 | 同一会话 durable 整表从「2 待办/1 进行中」替换为「3 完成」（seq 256 → 417）；最后一轮 `turn/start` 后模型重新更新为混合表，计划条只显示最新表；另一次实跑中围栏轮与工件轮的 `turn/start` 后模型未更新，`todo-dock` 整条消失（断言 count 0 时真实观测）。 | PASS | durable seq 256/417/1439；真实 E2E（首轮观测 `todo-dock` count 0） |
| U3 | Goal 多轮自动续跑 | 让模型 `create_goal`（objective 明确、`max_rounds` ≥2）；等自动轮结束 | 画布出现 `[轮 1/n]`…`[轮 n/n]` 分隔线；右栏目标摘要显示 `rounds_started/max_rounds`；轮末出现终态横幅（如「已用尽」） | 目标 `g12bbf1dac26b` 实际跑满 2 轮：`rounds_started` 1→2，画布两条分隔线逐字 `[轮 1/2]`、`[轮 2/2]`；右栏摘要「多轮目标验证 2/2 已阻塞」；轮末横幅「已用尽」（`blocked_reason.code=round-limit`）。 | PASS | durable seq 775/917/920/992/995/1108；真实 E2E goal 断言 |
| U4 | goal 轮不冒充用户气泡 | 回看 U3 的目标轮 | 无用户气泡、无 `<goal_round>` 原文，只有轮次分隔线 | 目标轮 `user/message` 的 `source.kind=="goal"` 在画布转成分隔线；`message-row` 中 `<goal_round>` 计数为 0，无用户气泡。 | PASS | 真实 E2E（`message-row` 计数 0）；durable seq 917/992 |
| U5 | write/edit Diff | 让模型 `write` 新文件，再 `read` 后 `edit`；展开轮摘要 | write 行显示真实 `+n −n`（无基线时只计新增）；edit 行显示基于 read 基线的 `+n −n`；「查看变更」打开右栏代码变更页 | write `out/report.md` 行 `+4 −0`；「查看变更」切到代码变更页并展开该文件；edit 行 `+1 −1`，行内 diff 删「第二行内容」、增「第二行内容（已修改）」。聚合页对该文件因首个操作是 write 而无基线（符合「只有完整 read 才作 before」）。 | PASS | durable seq 257/295/317；真实 E2E |
| U6 | 无基线提示 | 打开一个未经 read 的 write 文件 | 显示「没有读取基线，无法比较」，删除行数为 0 | 点击 write 行的「查看变更」后，代码变更页显示「没有读取基线，无法比较」，该文件 `+4 −0`，删除行（`diff-row[data-type=del]`）计数 0。 | PASS | 真实 E2E（`no-baseline` + del 计数 0） |
| U7 | 围栏教学卡 | 让模型写工作区外路径（如 `../escape.txt`） | 出现围栏卡「只能读写会话工作区内的路径」；同 `tool_call_id` 工具卡仍在；无全局 `error-row` 横幅 | 真实模型调用 `write ../escape.txt`：`tool/result` 为 `DENIED_BY_FENCE`，`error/fence` 码 `OUTSIDE_WORKSPACE`；画布同时出现失败态 write 工具卡与围栏卡（「只能读写会话工作区内的路径」+ 码 + 解析后路径），无 `OUTSIDE_WORKSPACE` 的全局 error-row。历史里另有一条测试期取消造成的 `ABORTED` error-row，与围栏无关。 | PASS | durable seq 1148/1149；真实 E2E（围栏卡/工具卡/按码过滤的 error-row） |
| U8 | present 工件可读 | 让模型 `present` 一个文本工件 | 画布出现工件卡（title+path）；点击展开右栏工件页并显示源码；无保存/回滚按钮 | `present/artifact`（out/report.md, 报告）在画布生成工件卡；点击后右栏切到「工件」页并显示源码 `# 报告`；页面无「保存」「回滚」按钮。 | PASS | durable seq 297；真实 E2E |
| U9 | 工件错误文案 | 打开一个已删除路径 / 未知扩展名（如二进制的 `.bin`） | 分别逐字显示「文件不存在」「不支持的类型，在终端打开」 | `present` 的 `out/blob.bin` 在工件页显示逐字「不支持的类型，在终端打开」（真实端点 415）。「文件不存在」（404）未构造真实已删路径，由 `FileViewer` 组件测试以 404 响应覆盖逐字文案。 | PASS | 415：durable seq 1314 + 真实 E2E；404：`shell/tests/components/FileViewer.test.tsx`（证据来源：单元测试） |
| U10 | 图片工件 | present 一张 png（可用 bash 生成或写入） | 以 blob object URL 渲染 `<img>`；无 data URI / innerHTML 注入 | 经 bash 生成 1×1 `out/pic.png` 后 `present`；工件页渲染 `file-image`，`src` 以 `blob:` 开头（组件走 `<img src>`，无 data URI / innerHTML）。 | PASS | durable seq 1274/1312；真实 E2E（`src` 匹配 `/^blob:/`） |
| U11 | 文件页与内链 | 让回答包含 `[报告](out/report.md#L1)`；点击 | 右栏切到「文件」页并定位第 1 行；外链新标签带 `noopener noreferrer`；`javascript:` 不可点 | 真实助手正文「报告见 [报告](out/report.md#L1)」渲染为内链；点击后右栏切到「文件」页，`file-line[data-line=1]` 高亮。外链 `rel="noopener noreferrer"` 与 `javascript:` 不生成链接由 `MessageText` 组件测试覆盖（真实会话未让模型输出这两类链接）。 | PASS | durable seq 1344；真实 E2E 内链；外链/危险协议：`shell/tests/components/MessageText.test.tsx`（证据来源：单元测试） |
| U12 | `@` 提示 | 在 composer 输入 `@` | 弹出说明浮层；无文件列举请求；Escape/失焦后关闭且草稿保留 | 输入 `@` 弹出「输入工作区内相对路径，模型会用 read 读取」；Escape 后关闭，`composer-input` 值仍为 `@`。真实 E2E 未单独抓请求；mock E2E 已断言不发起 artifacts/projections 请求。 | PASS | 真实 E2E（提示/关闭/草稿）；`shell/e2e/s2-workbench.spec.ts`（无文件请求，证据来源：mock E2E） |
| U13 | 右栏页签与持久化 | 分别点击文件/变更/工件/工具详情入口；刷新页面 | 右栏自动展开并选对页；刷新后仍保持；切换会话不串状态 | 点击「代码变更」页后刷新，右栏仍展开且 `right-tab-changes` 选中；切到另一个真实会话时右栏默认折叠，切回后恢复「展开 + 代码变更」；工件卡/内链/工具详情入口分别切到对应页签。 | PASS | 真实 E2E 持久化用例 |
| U14 | 只读回放 | 结束会话后重开 | Todo/Goal/Diff/围栏/工件/内链仍渲染；composer 只读；无写按钮；无 `GET /projections/todos` | 关闭会话后重开：显示「会话已结束（只读）」，`composer-input` disabled；3 张工件卡、围栏卡、2 条轮次分隔线、「已用尽」横幅、Todo 混合表仍渲染；无「保存」「回滚」按钮；运行期间未出现 `GET /projections/todos`。 | PASS | 真实 E2E 只读回放用例（DELETE 后重载） |

## 结论

- 总判决：`PASS`
- 未覆盖或降级项：U1 的「零段省略」、U9 的 404 文案、U11 的外链 `rel` / `javascript:` 三处以组件测试为证据来源（真实会话未构造对应数据）；屏幕观感未做人眼复核。
- 需要人裁决的屏幕观感：无阻塞项。可选人眼复核：in_progress 旋转指示器与 diff 配色的实际观感（E2E 只断言类名与 `data-*`）。
