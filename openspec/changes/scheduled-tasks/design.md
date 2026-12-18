# scheduled-tasks design

## 形状

### 表达式（`schedule/expressions.py`）

- `parse_schedule(kind, expression)`：`kind` 只有 `cron` / `interval`；失败一律 `ScheduleError`（纯函数，不碰时钟）。
- cron：五字段（分 时 日 月 周），支持 `*`、`n`、`a-b`、`*/n`、`a-b/n` 与逗号列表；周字段 `7` 折成 `0`；不支持名字与 `?`。
- 日与周都限定时取**或**（标准 cron），否则各自都要匹配。
- interval：`(\d+)([smhd])`，秒数必须大于零；语义是绝对时长，与 DST 无关。
- `next_run(spec, after, zone)` 返回 UTC aware：cron 在 `zone` 的墙钟里逐日找下一天匹配的（时:分）组合；`_localize` 用 `fold=0` 定址并做往返校验，跳变缺口里的墙钟返回 `None`（跳过），回拨重复的墙钟只产出第一次出现。搜索上限 4 年，超出报错（如 `0 0 30 2 *`）。

### 持久化（`schedule/store.py`）

`~/.config/minihns/schedules.json`（`MINIHNS_CONFIG_DIR` 覆盖；与 providers 同一个根）：

```json
{"version": 1, "tasks": [{"id", "name", "prompt", "kind", "expression", "timezone",
  "workspace", "provider_id", "permissions", "enabled", "created_at", "last_slot",
  "last_run", "consecutive_failures", "paused_reason"}]}
```

- 定义与运行时状态同一条记录：`last_slot` 是恢复后判定「错过了没有」的唯一依据。
- 原子写：临时文件先 0600 再 `os.replace`，目录 0700。
- 坏文件 → 空列表 + 一句原因（宿主 stderr 打出来），不抛异常；单条读不出只丢那一条并报数。
- 上限 `MAX_SCHEDULES = 20`；连续失败阈值 `MAX_CONSECUTIVE_FAILURES = 3`。

### 运行时（`schedule/runtime.py`）

`Scheduler(store, runner, clock, tick_seconds=20, max_consecutive_failures=3)`，依赖全部注入：

- `tick(now)`：对每个启用的任务算「`last_slot` 之后的下一个计划时刻」；`<= now` 即到期。
  - 到期先把 `last_slot = now`（消费掉这个计划时刻），再决定跑还是跳过。
  - 已有任务在跑 → 记 `last_run.result = "skipped"`，原因 `previous_run_running`（同任务）/ `another_task_running`（别的任务）；跳过不计连续失败。
  - 否则 `asyncio.create_task(runner(task))`，单飞。
- `_record`：成功清零连续失败；失败 +1，达到阈值就 `enabled=False` 并写 `paused_reason = "连续失败 N 次：<reason>"`。
- `start()` / `stop()`：20 秒轮询；`stop()` 等在跑的任务收尾。
- `next_run_at(task)`：给界面算「下次运行」，锚点是 `last_slot`（没有就 `now`）。

### 宿主接线（`cli/schedules.py` + `cli/host.py`）

- `make_scheduler(state, environ)`：存储按配置目录、时钟 `datetime.now(UTC)`、执行器 = `run_task`。
- `run_task`：解析任务 → `AssemblyRequest`（workspace / sandbox / approval / network_access 取自任务；provider 记录换成端点四项 + 进程内 token）→ `create_session`（`entry=host`）→ `submit_message(..., trigger={"kind": "schedule", "id": id})` → 等 `handle.task` → 读最后一条 `turn/end.stop_reason` → `close_session` 释放额度。
- 成功的判据只有 `MODEL_COMPLETED` 且会话不是 `ended_by_failure`；其余 stop_reason 与 `NO_TURN_END` 都算失败。
- `provider_id == ""` 表示跟随宿主默认 provider（测试与「没配 provider」的部署都走这条路）。
- `task_from_body` / `patch_task`：先全校验再落盘；未知字段、缺字段、坏表达式、坏时区、相对/不存在的 workspace、越权的权限位都是 400。PATCH 换表达式或时区会把 `last_slot` 重置为现在（不拿旧表达式的时刻补跑），任何成功 PATCH 与「重新启用」都清零连续失败与暂停原因。
- 端点在 `HostServer`：`GET|POST /schedules`、`PATCH|DELETE /schedules/{id}`；`state.scheduler is None` 时 503 `SCHEDULES_UNAVAILABLE`。
- `capabilities` 追加 `schedules: MAX_SCHEDULES`；壳只认正整数。

### 记录（`loop/turn_loop.py`）

`run_turn(..., message_trigger=...)` 在 `user/message.payload` 上追加 `trigger`。`submit_message` / `QueueMessage` / `_begin_turn` / `_run_turn` 全程透传；goal 轮次与技能注入不带它。`protocol` 仍 `1`：这是既有 payload 的加法字段。

### 壳（`shell/src`）

- `core/schedules.ts`：纯展示与表单校验（摘要、结果文案、原因翻译、本地时间、默认时区、必填校验、权限警示）。
- `runtime/types.ts` 的 `HealthCapabilities` 加可选 `schedules`；`runtime/controller.ts` 四个端点函数。
- `stores/app.ts`：`schedules / schedulesLoaded / schedulesError / schedulesOpen` 与 `openSchedules / closeSchedules / loadSchedules / createSchedule / patchSchedule / removeSchedule`；创建与 PATCH 只替换一行，不重拉整表。
- `components/SchedulesPanel.tsx`：挂载即 `GET /schedules`；列表行（启停、编辑、删除、下次运行、最近结果、自动暂停原因）；新建/编辑表单（名称、内容、类型、表达式、时区、工作目录、provider、三项权限 + 逐项警示）；顶部写明「应用运行时执行；睡眠或关掉应用期间错过的时刻，唤醒后只补一次」。
- 入口：左栏图标 `schedules-open`，仅在 `scheduleLimit(health.capabilities.schedules) > 0` 时渲染。

## 接缝与测试策略

| 接缝 | 判据 |
|---|---|
| ① 内核纯函数（新增子缝） | `tests/test_schedule_{expressions,store,runtime}.py`：字段展开、UTC 时刻、DST 跳变/回拨、补跑一次、忙时跳过、连续失败暂停、重启后不重跑；假时钟 + 假 runner，不真等 |
| ② 工具注册与管线（宿主侧执行器） | `tests/test_schedule_host_runner.py`：任务 → 会话（workspace / provider / trigger）、provider 缺失与固定工作区是失败、校验失败一条不落 |
| ② 消息记录 | `tests/test_schedule_trigger.py`：带 trigger 的消息落 `user/message.payload.trigger`，普通消息没有 |
| ⑥ CLI 黑盒 | `tests/test_cli_host_schedules.py`：CRUD、校验、重启后仍在、上限、能力键；协议冻结面清单加四条 |
| 壳（vitest） | `shell/tests/schedules.test.ts`（纯函数）、`shell/tests/components/SchedulesPanel.test.tsx`（挂载拉取、启停 PATCH、新建 POST、必填、警示、错误保留列表、能力门控） |

## 关键取舍

1. **调度在宿主，不在浏览器**（ADR-0071）：浏览器关掉任务照跑；代价是「应用」= 宿主进程。
2. **消费计划时刻而不是排队**：一次 tick 里任务只跑一次，停机再久也只补一次。
3. **单飞**：不并发多个任务；忙时记 skipped 而不是排队，界面能看出「被跳过」。
4. **成功只看 `MODEL_COMPLETED`**：`FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED` / `PROVIDER_ERROR` 都计入连续失败。
