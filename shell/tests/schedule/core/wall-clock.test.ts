import { describe, expect, it } from "vitest";
import { isWallClockEnd, isWallClockStart } from "../../../src/schedule/core/wall-clock";

describe("wall-clock predicates", () => {
  it("isWallClockStart accepts regular HH:mm only", () => {
    expect(isWallClockStart("00:00")).toBe(true);
    expect(isWallClockStart("09:30")).toBe(true);
    expect(isWallClockStart("23:59")).toBe(true);
  });

  it("isWallClockStart rejects the 24:00 day boundary and malformed input", () => {
    expect(isWallClockStart("24:00")).toBe(false);
    expect(isWallClockStart("24:01")).toBe(false);
    expect(isWallClockStart("9:00")).toBe(false);
    expect(isWallClockStart("09:60")).toBe(false);
    expect(isWallClockStart("2026-08-01T09:00:00Z")).toBe(false);
    expect(isWallClockStart("")).toBe(false);
  });

  it("isWallClockEnd additionally accepts the 24:00 day boundary", () => {
    expect(isWallClockEnd("00:00")).toBe(true);
    expect(isWallClockEnd("23:59")).toBe(true);
    expect(isWallClockEnd("24:00")).toBe(true);
  });

  it("isWallClockEnd rejects malformed input", () => {
    expect(isWallClockEnd("24:01")).toBe(false);
    expect(isWallClockEnd("9:00")).toBe(false);
    expect(isWallClockEnd("09:60")).toBe(false);
    expect(isWallClockEnd("")).toBe(false);
  });
});
