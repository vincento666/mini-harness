import { expect, test } from "vitest";

import {
  DEFAULT_DAILY_CAPACITY_MINUTES,
  overCapacityByDate,
  scheduledMinutesByDate,
} from "../../../src/schedule/core/capacity";
import type { FixtureNode } from "../../../src/schedule/core/types";

function node(patch: Partial<FixtureNode>): FixtureNode {
  return {
    id: "n1",
    projectId: "alpha",
    title: "n1",
    kind: "task",
    status: "planned",
    date: "2026-07-22",
    ...patch,
  };
}

test("default capacity is 480 minutes", () => {
  expect(DEFAULT_DAILY_CAPACITY_MINUTES).toBe(480);
});

// 原 workbench 的「web fallback 与服务层默认值一致」钉住 @schedule-workbench/core
// 的 DEFAULT_DAILY_CAPACITY_MINUTES；该包未迁移，这里保留注释说明该一致性待
// 宿主侧 workspace 默认值落地时再钉。

test("scheduledMinutesByDate sums timed time_blocks per date", () => {
  const nodes = [
    node({ id: "a", kind: "time_block", startsAt: "09:00", endsAt: "10:00" }),
    node({ id: "b", kind: "time_block", startsAt: "10:30", endsAt: "11:00" }),
    node({
      id: "c",
      kind: "time_block",
      date: "2026-07-23",
      startsAt: "14:00",
      endsAt: "16:00",
    }),
  ];
  const sums = scheduledMinutesByDate(nodes);
  expect(sums.get("2026-07-22")).toBe(90);
  expect(sums.get("2026-07-23")).toBe(120);
});

test("date-level items never count (task/milestone, untimed time_block, inbox)", () => {
  const nodes = [
    node({ id: "a", kind: "task" }),
    node({ id: "b", kind: "milestone" }),
    node({ id: "c", kind: "time_block" }),
    node({ id: "d", kind: "time_block", date: "", startsAt: "09:00", endsAt: "10:00" }),
  ];
  expect(scheduledMinutesByDate(nodes).size).toBe(0);
});

test("a block ending at 24:00 counts its full length (day boundary is a valid endsAt)", () => {
  const nodes = [
    node({ id: "a", kind: "time_block", startsAt: "22:00", endsAt: "24:00" }),
  ];
  expect(scheduledMinutesByDate(nodes).get("2026-07-22")).toBe(120);
});

test("blocks with a non-positive range contribute nothing", () => {
  const nodes = [
    node({ id: "a", kind: "time_block", startsAt: "10:00", endsAt: "09:00" }),
  ];
  expect(scheduledMinutesByDate(nodes).size).toBe(0);
});

test("overCapacityByDate warns only when the sum strictly exceeds capacity", () => {
  const nodes = [
    node({ id: "a", kind: "time_block", startsAt: "09:00", endsAt: "10:00" }),
    node({
      id: "b",
      kind: "time_block",
      date: "2026-07-23",
      startsAt: "09:00",
      endsAt: "10:00",
    }),
  ];
  expect(overCapacityByDate(nodes, 60).size).toBe(0);
  const over = overCapacityByDate(nodes, 59);
  expect(over.size).toBe(2);
  expect(over.get("2026-07-22")).toBe(60);
});
