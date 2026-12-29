/** 时长文案：向上取整到秒、1s 下限、无前导零；负值夹 0。 */
export function formatElapsed(ms: number): string {
  return `${Math.max(1, Math.ceil(Math.max(0, ms) / 1000))}s`;
}

/** 总标题的用时文案：秒 / 分秒 / 时分（dsh 的「用时 5 分 17 秒」），零位不进文案。 */
export function formatDuration(ms: number): string {
  const total = Math.max(1, Math.round(Math.max(0, ms) / 1000));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  if (hours > 0) return minutes > 0 ? `${hours} 小时 ${minutes} 分` : `${hours} 小时`;
  if (minutes > 0) return seconds > 0 ? `${minutes} 分 ${seconds} 秒` : `${minutes} 分`;
  return `${seconds} 秒`;
}
