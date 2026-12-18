# scheduled-tasks tasks

每个任务是一个 red → green 单切片；括号是接缝。分支按 400 行 / 20 文件上限堆叠，
**一支一个任务**，测试与它对应的实现在同一支（`git log` 的 task 编号与下面的复选框一一对应）。

## 1. 表达式与下次运行（① 新增子缝）

- [x] 1.1 红：`tests/test_schedule_expressions.py` 判据「`*/15` 展开成 0/15/30/45」「`7` 当周日」「日与周都限定时取或」→ 绿：`expressions.py` 的 `parse_schedule` / `_day_matches`
- [x] 1.2 红：判据「上海时区的 `0 9 * * *` 的下一次是 01:00Z」「间隔跨 DST 是绝对时长」→ 绿：`next_run` 按 `zone` 墙钟找、interval 绝对推进
- [x] 1.3 红：判据「春季 02:30 跳过」「秋季 01:30 只出现一次」→ 绿：`_localize` 往返校验 + `fold=0`
- [x] 1.4 红：判据「永远不匹配的表达式报错」→ 绿：4 年搜索上限 + `ScheduleError`

## 2. 任务定义与持久化（①）

- [x] 2.1 红：`tests/test_schedule_model.py` 判据「全字段往返相等」「缺省值（enabled=true / 权限全关 / last_run=null）」→ 绿：`model.py` 的 `ScheduledTask.payload` / `build_task`
- [x] 2.2 红：判据「坏可选字段降级而不是整条丢」「坏记录丢弃」「空 `provider_id` 是合法值」→ 绿：`task_of` 与 `_permissions_of` / `_last_run_of` / `_count_of`
- [x] 2.3 红：`tests/test_schedule_store.py` 判据「往返」「坏文件降级为空 + 一句原因」「单条坏记录只丢自己」→ 绿：`store.py` 的 `load()`
- [x] 2.4 红：判据「文件 0600 / 目录 0700」「chmod 不支持时容忍」→ 绿：原子写 + `_chmod`

## 3. 运行时（①）

- [x] 3.1 红：`tests/test_schedule_runtime.py` 判据「首次观察只锚定不运行」「到期只跑一次」→ 绿：`Scheduler.tick` / `_is_due`
- [x] 3.2 红：判据「错过三天只补一次」「错过多个间隔只补一次」→ 绿：消费计划时刻后 `last_slot = now`
- [x] 3.3 红：判据「上一轮没结束时记 skipped 且不计失败」「别的任务在跑也记 skipped」→ 绿：单飞 + 两种原因码
- [x] 3.4 红：判据「连续三次失败自动暂停并留原因」「成功后清零」「重新启用清暂停」→ 绿：`_record` / `set_enabled`
- [x] 3.5 红：判据「重启后同一时刻不再跑一次」「坏时区暂停」「轮询循环的启停与取消」→ 绿：`last_slot` 落盘 + `_is_due` 降级 + `start/stop/_poll`

## 4. 触发记录与宿主侧执行（②）

- [x] 4.1 红：`tests/test_schedule_trigger.py` 判据「带 trigger 的消息落 `user/message.payload.trigger`」「普通消息没有」→ 绿：`run_turn(message_trigger=...)` 与 `submit_message(trigger=...)`
- [x] 4.2 红：`tests/test_schedule_host_runner.py` 判据「一次运行新建会话、provider/workspace 取自任务、跑完关会话」→ 绿：`run_task`
- [x] 4.3 红：判据「缺字段 / 坏表达式 / 坏时区 / 相对工作目录 / 越权权限位都是 400」→ 绿：`task_from_body` 与 `_fields`
- [x] 4.4 红：判据「暂停中的任务只改 name 也清零连续失败与暂停原因」「换表达式重置 `last_slot`」→ 绿：`patch_task`
- [x] 4.5 红：判据「视图含 `next_run_at` / `last_run` / `paused_reason`」「上限 20 条」→ 绿：`task_view` 与 `MAX_SCHEDULES`

## 5. 宿主端点与协议加法（⑥）

- [x] 5.1 红：`tests/test_cli_host_schedules.py` 判据「创建/列出/启停/删除往返」→ 绿：四条路由
- [x] 5.2 红：判据「重启后任务仍在」「上限」「未知 id 404」→ 绿：`ScheduleStore` 落盘 + `SCHEDULE_NOT_FOUND`
- [x] 5.3 红：判据「`capabilities.schedules == 20` 且 `protocol == 1`」「没有调度器时四个端点都 503 `SCHEDULES_UNAVAILABLE`」→ 绿：`_capabilities` 追加键 + `_schedules_unavailable`
- [x] 5.4 红：协议冻结面清单加四条（`GET /schedules` 200、空体 POST 400、未知 id 的 PATCH/DELETE 404）→ 绿：路由注册

## 6. 壳（vitest）

- [x] 6.1 红：`shell/tests/schedules.test.ts` 判据「摘要/结果文案/原因翻译/必填/警示/能力上限」→ 绿：`core/schedules.ts`
- [x] 6.2 红：`shell/tests/schedules-store.test.ts` 判据「load 写入列表」「PATCH 只换一行」「失败保留列表」「401 回 no-token」→ 绿：`schedules` store 动作
- [x] 6.3 红：`shell/tests/components/SchedulesPanel.test.tsx` 判据「挂载即拉一次」「启停只发一次 PATCH」「删除只发一次 DELETE」「宿主错误保留列表」→ 绿：面板列表与行操作
- [x] 6.4 红：判据「新建 POST 且权限全关」「编辑回填并只发一次 PATCH」「必填缺失不发请求」「危险权限有两条警示」→ 绿：面板表单
- [x] 6.5 红：判据「能力键缺失不显示入口」「有上限时打开浮窗」→ 绿：`scheduleLimit` 门控 + `Dialog`

## 7. 收尾四项（固定）

- [ ] 7.1 真实端点验收：用真实 provider（OpenRouter）跑一条 `interval` 任务，确认新会话、`trigger`、结果落库
- [ ] 7.2 UAT 验收：独立代理按 `docs/verification/scheduled-tasks-uat.md` 跑场次并独立判决（人专场次先问）
- [ ] 7.3 变异测试一轮：改坏表达式/补跑/跳过/暂停各一处，记录 `docs/verification/scheduled-tasks-mutation.md`
- [ ] 7.4 Learning Gate：可执行 / 判断 / 一次性三类写进 `docs/lessons.md` 收件箱
