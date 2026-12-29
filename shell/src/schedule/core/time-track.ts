// Full-day time-range track math (005.UAT R2). The track spans 00:00–24:00
// so any stored HH:mm stays representable; "24:00" is the end-only day
// boundary (see packages/core wall-clock). Pure and lib-local so the
// inspector track and unit tests share one copy.

export const TRACK_MIN = 0; // 00:00
export const TRACK_MAX = 1440; // 24:00
export const SNAP_MINUTES = 15;

export function toMinutes(clock: string): number {
  const [h = 0, m = 0] = clock.split(":").map(Number);
  return h * 60 + m;
}

export function toClock(minutes: number): string {
  const hh = Math.floor(minutes / 60);
  const mm = minutes % 60;
  return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
}

export function snapToStep(minutes: number, step = SNAP_MINUTES): number {
  return Math.round(minutes / step) * step;
}

/** Start handle: ≥ 00:00, at least one snap step before the end, never 24:00. */
export function clampStart(minutes: number, end: number | null): number {
  const upper = (end ?? TRACK_MAX) - SNAP_MINUTES;
  return Math.max(TRACK_MIN, Math.min(minutes, upper));
}

/** End handle: at least one snap step after the start, ≤ 24:00. */
export function clampEnd(minutes: number, start: number): number {
  return Math.min(TRACK_MAX, Math.max(minutes, start + SNAP_MINUTES));
}
