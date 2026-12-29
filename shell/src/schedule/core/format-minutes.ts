// This module is imported by the root vitest suite (NodeNext resolution) and
// by the Next app (bundler resolution): like table-view.ts/timer-math.ts it
// must stay free of runtime relative imports. The unit labels are injected
// (strings.tableView.durationUnits) for the same reason.

/** Unit labels for formatMinutesAdaptive (strings.tableView.durationUnits). */
export interface DurationUnitLabels {
  minute: string;
  hour: string;
  day: string;
  week: string;
}

/**
 * 006.UAT R2: adaptive duration display for the table 实际/预估 columns
 * (Asana/Monday/ClickUp-style units). Pure display formatting — sorting
 * stays numeric on raw minutes (lib/table-view.ts), and the caller keeps
 * the empty/dash semantics (this is only called with a real value).
 *
 * <60 → integer minutes; 60–1439 → hours; 1440–10079 → days; ≥10080 →
 * weeks. Non-minute units carry one decimal, dropped when it rounds to an
 * integer (90 → "1.5 小时", 120 → "2 小时").
 */
export function formatMinutesAdaptive(minutes: number, units: DurationUnitLabels): string {
  if (minutes < 60) return `${Math.floor(minutes)} ${units.minute}`;
  const [divisor, unit] =
    minutes < 1440
      ? ([60, units.hour] as const)
      : minutes < 10080
        ? ([1440, units.day] as const)
        : ([10080, units.week] as const);
  const rounded = (minutes / divisor).toFixed(1);
  const text = rounded.endsWith(".0") ? rounded.slice(0, -2) : rounded;
  return `${text} ${unit}`;
}
