import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import {
  collectUsage,
  stepSpeeds,
  usageFromResponse,
  windowOccupancy,
} from "../../src/core/metering";

function record(
  type: string,
  seq: number,
  payload: Record<string, unknown>,
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq, ts, payload };
}

function response(
  seq: number,
  stepId: string,
  usage: Record<string, unknown>,
  extra: Record<string, unknown> = {},
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return record("model/response", seq, { step_id: stepId, usage, ...extra }, ts);
}

function readFixture(name: string): EventRecord[] {
  const text = readFileSync(new URL(`../fixtures/${name}`, import.meta.url), "utf8");
  return text
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => JSON.parse(line) as EventRecord);
}

describe("usageFromResponse", () => {
  it("缺 input_tokens 时按 prompt_tokens - cache_read 算未缓存", () => {
    expect(
      usageFromResponse({ usage: { prompt_tokens: 100, cache_read_tokens: 30, completion_tokens: 7 } }),
    ).toEqual({ input_uncached: 70, cache_read: 30, cache_write: 0, output: 7 });
  });

  it("input_tokens 是整数时直接用，不再减缓存", () => {
    expect(
      usageFromResponse({ usage: { input_tokens: 11, cache_read_tokens: 3, output_tokens: 5 } }),
    ).toEqual({ input_uncached: 11, cache_read: 3, cache_write: 0, output: 5 });
  });

  it("output_tokens 为 0 或缺省时回落 completion_tokens", () => {
    expect(usageFromResponse({ usage: { input_tokens: 1, output_tokens: 0, completion_tokens: 9 } })?.output).toBe(9);
    expect(usageFromResponse({ usage: { input_tokens: 1, completion_tokens: 4 } })?.output).toBe(4);
  });

  it("没有 usage 或非对象返回 null（不猜）", () => {
    expect(usageFromResponse({})).toBeNull();
    expect(usageFromResponse({ usage: null })).toBeNull();
    expect(usageFromResponse({ usage: "x" })).toBeNull();
  });
});

describe("collectUsage", () => {
  it("同一步后写替换前一条，不重复累加", () => {
    const report = collectUsage([
      response(1, "s1", { input_tokens: 5, output_tokens: 10 }),
      response(2, "s1", { input_tokens: 5, output_tokens: 12 }),
    ]);
    expect(report.steps).toHaveLength(1);
    expect(report.total).toEqual({ input_uncached: 5, cache_read: 0, cache_write: 0, output: 12 });
    expect(report.hasUsage).toBe(true);
  });

  it("按 step 首见顺序输出并求和四桶", () => {
    const report = collectUsage([
      response(1, "b", { input_tokens: 1, cache_read_tokens: 2, cache_write_tokens: 3, output_tokens: 4 }),
      record("model/response", 2, { step_id: "compaction-1", purpose: "compaction", usage: { input_tokens: 10, output_tokens: 20 } }),
      response(3, "a", { input_tokens: 5, output_tokens: 6 }),
    ]);
    expect(report.steps.map((step) => step.step_id)).toEqual(["b", "compaction-1", "a"]);
    expect(report.total).toEqual({ input_uncached: 16, cache_read: 2, cache_write: 3, output: 30 });
  });

  it("无 usage 时 hasUsage=false 且总量为零", () => {
    const report = collectUsage([record("model/request", 1, { step_id: "s1" })]);
    expect(report.hasUsage).toBe(false);
    expect(report.total).toEqual({ input_uncached: 0, cache_read: 0, cache_write: 0, output: 0 });
  });

  it("真实 OpenRouter 会话与 minihns usage 逐桶相等", () => {
    const records = readFixture("usage-real.jsonl");
    const expected = JSON.parse(
      readFileSync(new URL("../fixtures/usage-expected.json", import.meta.url), "utf8"),
    ) as {
      steps: Array<{ step_id: string } & Record<string, number>>;
      total: Record<string, number>;
    };
    const report = collectUsage(records);
    expect(report.total).toEqual(expected.total);
    expect(report.steps.map((step) => step.step_id)).toEqual(expected.steps.map((step) => step.step_id));
    for (const [index, step] of report.steps.entries()) {
      expect(step.usage).toEqual({
        input_uncached: expected.steps[index].input_uncached,
        cache_read: expected.steps[index].cache_read,
        cache_write: expected.steps[index].cache_write,
        output: expected.steps[index].output,
      });
    }
  });
});

describe("windowOccupancy", () => {
  function session(window: unknown, reserve: unknown = 100): EventRecord {
    return record("session/start", 0, { window, reserve });
  }

  it("分子取最近带 usage 的响应四桶和，分母与 reserve 来自 session/start", () => {
    const records = [
      session(1000, 100),
      response(1, "s1", { input_tokens: 100, cache_read_tokens: 200, output_tokens: 300 }),
      response(2, "s2", { input_tokens: 400, cache_read_tokens: 100, output_tokens: 300 }),
    ];
    expect(windowOccupancy(records)).toMatchObject({
      used: 800,
      limit: 1000,
      reserve: 100,
      ratio: 0.8,
      reserveRatio: 0.1,
      level: "normal",
    });
  });

  it("恰好 80% 不转琥珀，81% 琥珀；恰好 95% 不转红，96% 红", () => {
    const at = (n: number) => windowOccupancy([session(1000), response(1, "s", { input_tokens: n })])?.level;
    expect(at(800)).toBe("normal");
    expect(at(810)).toBe("amber");
    expect(at(950)).toBe("amber");
    expect(at(960)).toBe("red");
  });

  it("缺 window、window<=0 或无 usage 时不渲染占用", () => {
    expect(windowOccupancy([record("session/start", 0, {})])).toBeNull();
    expect(windowOccupancy([session(0)])).toBeNull();
    expect(windowOccupancy([session(1000)])).toBeNull();
  });
});

describe("stepSpeeds", () => {
  it("步末速率用首末 chunk 时间差，四舍五入整数", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      record("assistant/chunk", 2, { step_id: "s1", delta: { text: "a" } }, "2026-12-10T00:00:01Z"),
      record("assistant/chunk", 3, { step_id: "s1", delta: { text: "b" } }, "2026-12-10T00:00:03Z"),
      response(4, "s1", { input_tokens: 1, output_tokens: 25 }, {}, "2026-12-10T00:00:03Z"),
    ];
    expect(stepSpeeds(records).get("s1")).toEqual({ tokensPerSecond: 13, running: false });
  });

  it("缺 chunk 时退化为 response.ts - request.ts", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      response(2, "s1", { input_tokens: 1, output_tokens: 10 }, {}, "2026-12-10T00:00:02Z"),
    ];
    expect(stepSpeeds(records).get("s1")).toEqual({ tokensPerSecond: 5, running: false });
  });

  it("流式中 running=true，流式无速率；compaction 步不参与", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }),
      record("model/request", 2, { step_id: "c1", purpose: "compaction" }),
      response(3, "c1", { input_tokens: 1, output_tokens: 10 }),
    ];
    const speeds = stepSpeeds(records);
    expect(speeds.get("s1")).toEqual({ tokensPerSecond: null, running: true });
    expect(speeds.has("c1")).toBe(false);
  });
});
