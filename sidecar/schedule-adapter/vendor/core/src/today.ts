/**
 * Local calendar day (`YYYY-MM-DD`) of `now` in the given IANA time zone.
 * This is the timezone-safe replacement for `toISOString().slice(0, 10)`,
 * which always reports the UTC day.
 */
export function todayInTimeZone(now: Date, timeZone: string): string {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const get = (type: string): string =>
    parts.find((part) => part.type === type)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}`;
}
