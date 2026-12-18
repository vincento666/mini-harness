# 0071 定时任务在宿主进程里调度，表达式是墙钟语义

## Status

accepted（2026-12-18，change `scheduled-tasks`；实现前的读法裁决）

## Context

「常规定时任务」的定时器可以放两处：浏览器壳（`runtime` 里的 `setInterval`）或宿主进程（`minihns host --http`）。放壳里必须把 cron 解析、时区/DST、跨重载的任务状态与「最近一次结果」全放进 `localStorage`，而且浏览器标签页一关任务就停、多标签页会重复触发。放宿主里则要回答「应用未运行时执行」是什么意思：本仓库没有 Electron 桌面壳的常驻形态（`scripts/portable/start.sh` 起的就是 host + web），「应用」= 宿主进程，宿主停就没有调度。另一个分叉是表达式语义：cron 的钟点按 UTC 还是任务时区解释，以及 DST 跳变/回拨时该跑几次。

## Decision

调度器 SHALL 跑在宿主进程里（`minihns host --http` 启动时装配，`ScheduleStore` 落 `~/.config/minihns/schedules.json`），浏览器壳只经 `/schedules` 端点读写定义与结果。cron 表达式 SHALL 按任务声明的 IANA 时区解释为**本地墙钟**；固定间隔 SHALL 是绝对时长。DST 规则：春季不存在的钟点跳过（不提前不顺延），秋季重复的钟点只在第一次出现时跑一次。停机或睡眠期间错过的计划时刻 SHALL 只补跑一次，跑完把已消费时刻推进到当前。

## Consequences

- 正面：任务定义与结果只有一份真源；浏览器关掉任务照跑；多标签页不会重复触发；协议只加四个端点与一个能力键，`protocol` 仍 `1`。
- 负面：宿主没运行（关掉应用、机器关机）就不执行，界面必须把这句话写出来；「应用」在部署文档里指的是 host + web 这一栈，不是浏览器标签页。
- 可回退性：删掉四个端点、`capabilities.schedules` 与 `trigger` 字段即可回到原状；`schedules.json` 是独立文件，旧日志无需迁移。
