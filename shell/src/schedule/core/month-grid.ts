// Month-grid calendar math for the inspector date popover (005.UAT R2).
// All dates are ISO plain dates ("YYYY-MM-DD") computed in UTC so the grid
// never depends on the runtime timezone; display formatting lives in
// lib/strings.ts (formatDayZh).

const DAY_MS = 86400000;
const pad = (n: number) => String(n).padStart(2, "0");

const parseIso = (iso: string) => new Date(`${iso}T00:00:00Z`);
const toIso = (d: Date) =>
  `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;

/** Local "today" as a plain date (the only place the local zone is read). */
export function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function addDays(iso: string, n: number): string {
  return toIso(new Date(parseIso(iso).getTime() + n * DAY_MS));
}

/** Month arithmetic keeping the day, clamped to the target month's length. */
export function addMonths(iso: string, n: number): string {
  const [y = 1970, m = 1, d = 1] = iso.split("-").map(Number);
  const target = new Date(Date.UTC(y, m - 1 + n, 1));
  const dim = new Date(
    Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0),
  ).getUTCDate();
  return toIso(
    new Date(
      Date.UTC(target.getUTCFullYear(), target.getUTCMonth(), Math.min(d, dim)),
    ),
  );
}

/**
 * Monday-start weeks (arrays of 7 ISO dates) covering the given month;
 * leading/trailing cells spill into the neighboring months.
 */
export function monthGridWeeks(year: number, month: number): string[][] {
  const first = Date.UTC(year, month - 1, 1);
  const lead = (new Date(first).getUTCDay() + 6) % 7; // Monday = 0
  const daysInMonth = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const cellCount = Math.ceil((lead + daysInMonth) / 7) * 7;
  const cells = Array.from({ length: cellCount }, (_, i) =>
    toIso(new Date(first + (i - lead) * DAY_MS)),
  );
  const weeks: string[][] = [];
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
  return weeks;
}
