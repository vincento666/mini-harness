import { expect, test } from "vitest";

import {
  groupMonthCellRows,
  groupMonthSlots,
  sortMonthNodes,
} from "../../../src/schedule/core/month-slots";
import type { FixtureNode } from "../../../src/schedule/core/types";

function node(
  id: string,
  slot?: { startsAt: string; endsAt: string },
): FixtureNode {
  return {
    id,
    projectId: "alpha",
    title: id,
    kind: slot ? "time_block" : "task",
    status: "planned",
    date: "2026-07-22",
    ...(slot ? { startsAt: slot.startsAt, endsAt: slot.endsAt } : {}),
  };
}

test("sortMonthNodes: timed blocks first sorted by startsAt, date-level trailing in arrival order", () => {
  const sorted = sortMonthNodes([
    node("plain-b"),
    node("pm", { startsAt: "14:00", endsAt: "15:00" }),
    node("am", { startsAt: "09:00", endsAt: "10:00" }),
    node("plain-a"),
  ]);
  expect(sorted.map((n) => n.id)).toEqual(["am", "pm", "plain-b", "plain-a"]);
});

test("groupMonthSlots (popover contract): identical slots merge, date-level forms one trailing group", () => {
  const groups = groupMonthSlots(
    sortMonthNodes([
      node("plain-a"),
      node("a1", { startsAt: "09:00", endsAt: "10:00" }),
      node("a2", { startsAt: "09:00", endsAt: "10:00" }),
      node("b", { startsAt: "09:00", endsAt: "10:30" }),
      node("plain-b"),
    ]),
  );
  expect(groups.map((g) => g.map((n) => n.id))).toEqual([
    ["a1", "a2"],
    ["b"],
    ["plain-a", "plain-b"],
  ]);
});

test("groupMonthCellRows: same-slot timed items share one row, different slots split", () => {
  const rows = groupMonthCellRows(
    sortMonthNodes([
      node("a1", { startsAt: "09:00", endsAt: "10:00" }),
      node("b", { startsAt: "11:00", endsAt: "12:00" }),
      node("a2", { startsAt: "09:00", endsAt: "10:00" }),
    ]),
  );
  expect(rows.map((r) => r.map((n) => n.id))).toEqual([["a1", "a2"], ["b"]]);
});

test("groupMonthCellRows: equal startsAt but different endsAt never merges", () => {
  const rows = groupMonthCellRows([
    node("short", { startsAt: "09:00", endsAt: "09:30" }),
    node("long", { startsAt: "09:00", endsAt: "10:00" }),
  ]);
  expect(rows.map((r) => r.map((n) => n.id))).toEqual([["short"], ["long"]]);
});

test("groupMonthCellRows: date-level items keep one row each (trailing stack)", () => {
  const rows = groupMonthCellRows(
    sortMonthNodes([
      node("plain-a"),
      node("t", { startsAt: "09:00", endsAt: "10:00" }),
      node("plain-b"),
    ]),
  );
  expect(rows.map((r) => r.map((n) => n.id))).toEqual([["t"], ["plain-a"], ["plain-b"]]);
});

test("groupMonthCellRows: equal slots separated by another slot stay two rows (consecutive grouping)", () => {
  const rows = groupMonthCellRows([
    node("a1", { startsAt: "09:00", endsAt: "10:00" }),
    node("b", { startsAt: "09:00", endsAt: "10:30" }),
    node("a2", { startsAt: "09:00", endsAt: "10:00" }),
  ]);
  expect(rows.map((r) => r.map((n) => n.id))).toEqual([["a1"], ["b"], ["a2"]]);
});
