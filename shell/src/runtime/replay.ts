/** 回放节拍：只在非 chunk 记录上落点，chunk 随前缀一起显示。 */
export type ReplaySpeed = 1 | 2 | 4;

export const REPLAY_INTERVAL_MS = 120;

export interface ReplayOptions {
  /** 升序的非 chunk durable seq。 */
  seqs: readonly number[];
  speed: ReplaySpeed;
  onTick: (seq: number) => void;
  onDone: () => void;
}

/** 纯节拍器：返回停止函数；停止后不再有待触发的 tick。 */
export function startReplayTicks({ seqs, speed, onTick, onDone }: ReplayOptions): () => void {
  if (seqs.length === 0) {
    onDone();
    return () => {};
  }
  let index = 0;
  const timer = setInterval(() => {
    const seq = seqs[index];
    if (seq === undefined) {
      clearInterval(timer);
      onDone();
      return;
    }
    onTick(seq);
    index += 1;
    if (index >= seqs.length) {
      clearInterval(timer);
      onDone();
    }
  }, REPLAY_INTERVAL_MS / speed);
  return () => clearInterval(timer);
}
