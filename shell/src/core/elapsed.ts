/** 时长文案：向上取整到秒、1s 下限、无前导零；负值夹 0。 */
export function formatElapsed(ms: number): string {
  return `${Math.max(1, Math.ceil(Math.max(0, ms) / 1000))}s`;
}
