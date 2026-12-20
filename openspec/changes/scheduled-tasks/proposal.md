# scheduled-tasks：常规定时任务（内核调度 + 壳层管理）

> 基线：`integration/nightly-2026-12-18` @ `24db8fe`。分支 `change/scheduler-0.1.5`（按 400 行上限堆叠）。

## 做什么

让「每天 9 点汇总变更」这类常规任务在**宿主进程活着的时候**按 cron 或固定间隔触发，每次开一个新会话。

- **内核调度模块**（`src/mini_harness/schedule/`）：5 字段 cron 与固定间隔（`30s`/`15m`/`2h`/`1d`）两种表达式；任务定义与运行时状态落 `~/.config/minihns/schedules.json`（0600，原子写）；时区按 IANA 名，DST 语义写死（春季不存在的钟点跳过、秋季重复的钟点只跑一次）。
- **触发落点**：每次运行新建独立会话；会话的 workspace 与 provider 取自任务定义；轮结束即关会话，释放 `MAX_SESSIONS` 额度。
- **记录归属**：该轮 `user/message.payload` 追加 `trigger: {kind: "schedule", id}`；加法，`protocol` 仍 `1`，MUST NOT 新增 durable 事件类型。
- **补跑与跳过**：应用没运行时什么都不执行；启动/唤醒后对每个任务最多补跑**一次**（不做全量追赶）。同一时刻只允许一个任务在跑，到期但忙时记一条 `skipped`。连续失败 3 次自动暂停并留下原因。
- **无人值守权限**：完全访问、自动批准、联网三项默认全关；任务定义可显式打开，但宿主要先有 `--allow-danger-full-access` / `--allow-auto-approval`，界面给逐项警示。
- **宿主端点**：`GET|POST /schedules`、`PATCH|DELETE /schedules/{id}`；`/health.capabilities` 追加 `schedules`（上限条数）作为能力探测键。
- **壳层面板**：定时任务列表、新建/编辑、启停、下次运行时间、最近一次结果（成功 / 失败 / 跳过及原因），并写明「应用运行时执行；睡眠或关掉应用期间错过的时刻，唤醒后只补一次」。

## 不做什么

- 不做 OS 级常驻（launchd / 任务计划程序 / systemd user unit）：宿主没运行就没有调度。
- 不做多任务并发执行、不做服务端调度、不做队列/重试/死信（G2 的范围）。
- 不改 `turn_loop` 的轮语义，不新增 durable 事件类型，`protocol` 不升版本。
- 不做「立即运行」按钮、cron 名字别名（`@daily`）、秒级 cron、任务分组与配额管理。

## DSH 对照

- **DSH 这么做**：扩展三轴里 schedule 是独立触发轴（`docs/reference/skills-and-commands.md` 记「schedule 6 个方法」），远端事件里有 `schedule/changed`（`docs/dsh-reference/DSH逆向分析报告.md`）；**没有拿到一手赋值点**，`docs/dsh-reference/` 只有索引，故本 change 的形状以用户已对齐的范围为准，不声称逐字段对齐。
- **mini 版简化**：不建独立的 schedule 扩展包与热更新通知，调度器随 `minihns host --http` 起一个 asyncio 循环；表达式只接受 cron 五字段与「数字+单位」两种；持久化用单个 JSON 文件而不是事件日志。

## 风险与代价

- **读法与裁决**：调度器放在**宿主进程**而不是浏览器壳（ADR-0071）。代价是「应用未运行」的语义等于「宿主没运行」；浏览器关掉但宿主还活着时任务照跑，这是特性不是遗漏。
- 无人值守默认 `approval: "ask"`：需要审批的工具会等到超时被拒，任务可能「成功但什么都没做」。界面文案与失败原因要能读出这一点。
- 停机期间错过的时刻只补一次：对「每小时一次」的任务，停机一天只会补一次，这是明确的取舍。
- 只允许一个任务在跑：长任务会让同刻到期的其它任务记 `skipped`。
