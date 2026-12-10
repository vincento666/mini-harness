import { describe, expect, it } from "vitest";
import { resolveTheme } from "../../src/core/theme";

describe("resolveTheme", () => {
  it("light/dark 直接取；system 跟系统；坏值回落 system 行为（light 基线）", () => {
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("blue", true)).toBe("dark");
    expect(resolveTheme(undefined, false)).toBe("light");
  });
});
