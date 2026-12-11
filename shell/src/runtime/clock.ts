/** 1s 心跳只用于时长/倒计时显示；组件不自己起定时器。隐藏标签页不 tick（判据见 clock.test.ts）。 */
export function startClock(onTick: (nowMs: number) => void): () => void {
  const tick = () => {
    if (document.visibilityState === "hidden") return;
    onTick(Date.now());
  };
  tick();
  const id = setInterval(tick, 1000);
  return () => clearInterval(id);
}
