export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

/** `system` 经 `prefers-color-scheme` 解析；坏值按 system 处理。 */
export function resolveTheme(preference: unknown, systemDark: boolean): ResolvedTheme {
  if (preference === "light" || preference === "dark") return preference;
  return systemDark ? "dark" : "light";
}
