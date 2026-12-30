// 文案切片：来源 schedule-workbench web/app/lib/strings.ts 的 `timer` 块，逐项一致；
// 只迁这一块，其余文案未迁移。timer-math.ts 用 `typeof strings["timer"]` 注入文案，
// 该模块因此保持无运行时相对 import。
export const strings = {
  timer: {
    startFocus: "开始专注",
    modeLabel: "专注模式",
    modes: {
      countdown: "倒计时",
      countup: "正计时",
      pomodoro: "番茄钟",
    },
    start: "开始",
    activeHint: "进行中：该事项的专注会话未结束",
    endedHint: "已过结束时间，无法计时",
    barLabel: "专注计时",
    pause: "暂停",
    resume: "继续",
    stop: "停止",
    pausedHint: "已暂停",
    pomodoroCount: (n: number) => `第 ${n} 个番茄`,
    break: "休息",
    overtime: "超时",
    liveRemaining: (clock: string) => `剩 ${clock}`,
    liveElapsed: (clock: string) => `已用 ${clock}`,
  },
};
