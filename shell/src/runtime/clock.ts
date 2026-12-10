/** 1s 心跳只用于时长/倒计时显示；组件不自己起定时器。 */
export function startClock(onTick: (nowMs: number) => void): () => void {
  onTick(Date.now());
  const id = setInterval(() => onTick(Date.now()), 1000);
  return () => clearInterval(id);
}
