import { useRef } from "react";

/**
 * 时长锚：客户端首次见到该 key 的时刻。key 变即重锚，key 为 null 不计时。
 * 返回 `nowMs - 锚点`（毫秒，负值夹 0），格式化交给调用方。
 */
export function usePhaseClock(key: string | null, nowMs: number): number | null {
  const anchor = useRef<{ key: string; at: number } | null>(null);
  if (key === null) return null;
  if (anchor.current === null || anchor.current.key !== key) {
    anchor.current = { key, at: Date.now() };
  }
  return Math.max(0, nowMs - anchor.current.at);
}
