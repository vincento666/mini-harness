import type { ActiveTimer, FixtureNode } from "./types.js";
import type { strings } from "./strings.js";

// This module is imported by the root vitest suite (NodeNext resolution) and
// by the Next app (bundler resolution): the two resolvers share no extension
// convention that Turbopack also accepts at runtime, so it must stay free of
// runtime relative imports. timeToMinutes therefore mirrors the canonical one
// in ../components/week-agenda-layout.ts — keep them in sync ("24:00" → 1440);
// tests/web/time-to-minutes.test.ts pins all three copies to the same values.
export function timeToMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(":").map(Number);
  return h! * 60 + m!;
}

export const POMODORO_FOCUS_SECONDS = 25 * 60;
export const POMODORO_CYCLE_SECONDS = 30 * 60;
export const DATE_LEVEL_PLANNED_MINUTES = 25;

export function formatClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(s / 3600);
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return hours > 0 ? `${hours}:${mm}:${ss}` : `${mm}:${ss}`;
}

/**
 * Planned session length in seconds: the block duration for timed blocks
 * (endsAt − startsAt), 25 minutes for date-level items.
 */
export function plannedSeconds(item: FixtureNode | null): number {
  if (item?.startsAt && item.endsAt) {
    const minutes = timeToMinutes(item.endsAt) - timeToMinutes(item.startsAt);
    if (minutes > 0) return minutes * 60;
  }
  return DATE_LEVEL_PLANNED_MINUTES * 60;
}

/**
 * Planned duration in minutes for the inspector line, or null when the item
 * carries no planned time (anything but a timed block with a positive range).
 */
export function plannedMinutes(item: FixtureNode): number | null {
  if (item.startsAt && item.endsAt) {
    const minutes = timeToMinutes(item.endsAt) - timeToMinutes(item.startsAt);
    if (minutes > 0) return minutes;
  }
  return null;
}

/** Wall-clock elapsed seconds: frozen while paused, startedAt + now while running. */
export function elapsedSeconds(timer: ActiveTimer, now: number): number {
  if (timer.paused) return timer.elapsedBeforePauseSeconds;
  const running = Math.floor((now - new Date(timer.startedAt).getTime()) / 1000);
  return timer.elapsedBeforePauseSeconds + Math.max(0, running);
}

/** Local wall-clock seconds-of-day for a timestamp (the browser/test-local zone). */
function secondsOfDay(now: number): number {
  const d = new Date(now);
  return d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds();
}

/**
 * Wall-clock ms when the session effectively began: pause/resume re-stamps
 * startedAt but keeps elapsedBeforePauseSeconds, so this stays constant.
 */
export function sessionStartMs(timer: ActiveTimer): number {
  return new Date(timer.startedAt).getTime() - timer.elapsedBeforePauseSeconds * 1000;
}

/**
 * Planned session length in seconds at a given start moment (005 UAT R1-2):
 * today's timed blocks count only endsAt − max(now, startsAt) — a mid-block
 * start plans the remaining part, an already-ended block plans zero.
 * Future-day blocks count the whole block; anything without a valid timed
 * range keeps the date-level default from plannedSeconds.
 */
export function plannedSecondsAt(item: FixtureNode | null, now: number, today: string): number {
  if (item?.date && item.startsAt && item.endsAt) {
    const start = timeToMinutes(item.startsAt) * 60;
    const end = timeToMinutes(item.endsAt) * 60;
    if (end > start) {
      if (item.date < today) return 0;
      if (item.date > today) return end - start;
      return Math.max(0, end - Math.max(secondsOfDay(now), start));
    }
  }
  return plannedSeconds(item);
}

/**
 * A timed block whose end has passed (today past endsAt, or any past-day
 * block): countdown/pomodoro cannot start on it; countup stays available.
 */
export function blockEnded(item: FixtureNode, now: number, today: string): boolean {
  if (!item.date || !item.startsAt || !item.endsAt) return false;
  if (item.date < today) return true;
  if (item.date > today) return false;
  return timeToMinutes(item.endsAt) * 60 <= secondsOfDay(now);
}

/**
 * Timer-bar progress fill (005 UAT R1-1), a 0→1 fraction: countdown fills
 * elapsed / planned (clamped full in overtime), pomodoro fills the current
 * 25-minute focus or 5-minute rest phase (resetting at each boundary).
 * Null for countup — no total exists, so no bar renders.
 */
export function timerProgressFraction(
  timer: ActiveTimer,
  item: FixtureNode | null,
  now: number,
  today: string,
): number | null {
  if (timer.mode === "countup") return null;
  const elapsed = elapsedSeconds(timer, now);
  const total = plannedSecondsAt(item, sessionStartMs(timer), today);
  if (timer.mode === "countdown") {
    return total > 0 ? Math.min(1, elapsed / total) : 1;
  }
  if (total - elapsed <= 0) return 1; // past the block's soft end: full
  const cyclePos = elapsed % POMODORO_CYCLE_SECONDS;
  return cyclePos < POMODORO_FOCUS_SECONDS
    ? cyclePos / POMODORO_FOCUS_SECONDS
    : (cyclePos - POMODORO_FOCUS_SECONDS) / (POMODORO_CYCLE_SECONDS - POMODORO_FOCUS_SECONDS);
}

/** The canonical field is `string | number` (005.2); the UI always wants a number. */
export function normalizeActualMinutes(value: string | number | undefined): number {
  const n = typeof value === "string" ? Number(value) : (value ?? 0);
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 0;
}

/**
 * Over-estimate (006.3): strictly more actual than estimated minutes. No
 * estimate → never a warning. Used by the inspector line and the table 实际
 * cell, the only two warning surfaces.
 */
export function isOverEstimate(actual: number, estimated: number | undefined): boolean {
  return estimated !== undefined && actual > estimated;
}

/**
 * Inspector progress line (005.4): 实际 X 分钟 / 计划 Y 分钟 for dated items
 * with actual or planned time; null when neither applies (or the item is
 * undated). While a session runs on the item, the 实际 figure ticks with the
 * wall clock (stored minutes + whole minutes elapsed this session).
 *
 * 006.3: `estimatedMinutes` rides along when set; the inspector then renders
 * 实际 X 分钟 / 预估 Y 分钟 instead (estimate shown when set, planned
 * otherwise). An estimate alone (no planned time, zero actual) still shows
 * the line.
 */
export function inspectorProgress(
  node: FixtureNode,
  activeTimer: ActiveTimer | null,
  now: number,
): { actual: number; planned: number; estimatedMinutes?: number } | null {
  if (!node.date) return null;
  let actual = normalizeActualMinutes(node.actualMinutes);
  if (activeTimer && activeTimer.itemId === node.id) {
    actual += Math.floor(elapsedSeconds(activeTimer, now) / 60);
  }
  const timed = plannedMinutes(node);
  if (timed === null && actual === 0 && node.estimatedMinutes === undefined) return null;
  return {
    actual,
    planned: timed ?? DATE_LEVEL_PLANNED_MINUTES,
    ...(node.estimatedMinutes !== undefined
      ? { estimatedMinutes: node.estimatedMinutes }
      : {}),
  };
}

/**
 * Live line inside the week-agenda block whose item has the active session
 * (005.4): mode-appropriate figure reusing the timer-bar math. The copy is
 * injected (strings.timer) so this module stays runtime-import-free.
 */
export function liveLineText(
  timer: ActiveTimer,
  item: FixtureNode | null,
  now: number,
  t: (typeof strings)["timer"],
): string {
  const elapsed = elapsedSeconds(timer, now);
  if (timer.mode === "pomodoro") {
    const cycleIndex = Math.floor(elapsed / POMODORO_CYCLE_SECONDS);
    const isBreak = elapsed % POMODORO_CYCLE_SECONDS >= POMODORO_FOCUS_SECONDS;
    return t.pomodoroCount(cycleIndex + 1) + (isBreak ? ` · ${t.break}` : "");
  }
  if (timer.mode === "countup") return t.liveElapsed(formatClock(elapsed));
  const remaining = plannedSeconds(item) - elapsed;
  return remaining > 0
    ? t.liveRemaining(formatClock(remaining))
    : `${t.overtime} ${formatClock(-remaining)}`;
}
