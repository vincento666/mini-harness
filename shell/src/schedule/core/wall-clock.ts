// Local wall-clock `HH:mm` predicates, interpreted against `plainDate`; no
// timezone math. `24:00` is the exclusive day boundary — only valid as
// `endsAt`; `startsAt` must be a regular HH:mm.
// Kept in a standalone module (and subpath export) so browser client
// components can import the predicates without pulling the storage layer.

/** Strict local wall-clock `HH:mm` (00:00–23:59); the valid `startsAt` shape. */
export function isWallClockStart(value: string): boolean {
  return /^([01]\d|2[0-3]):[0-5]\d$/.test(value);
}

/** `isWallClockStart` plus the `24:00` day boundary; the valid `endsAt` shape. */
export function isWallClockEnd(value: string): boolean {
  return isWallClockStart(value) || value === "24:00";
}
