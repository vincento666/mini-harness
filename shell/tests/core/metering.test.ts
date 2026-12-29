import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import {
  cacheHitRateText,
  collectUsage,
  formatTokens,
  latestRate,
  rateRanges,
  sessionRate,
  sessionTtft,
  ttftText,
  stepSpeeds,
  turnCount,
  turnUsage,
  turnUsageAt,
  turnUsageRanges,
  usageCsv,
  usageFromResponse,
  usageSum,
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

  it("流式中 running=true，流式无速率；纯 compaction 步不参与", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }),
      record("model/request", 2, { step_id: "c1", purpose: "compaction" }),
      response(3, "c1", { input_tokens: 1, output_tokens: 10 }, { purpose: "compaction" }),
    ];
    const speeds = stepSpeeds(records);
    expect(speeds.get("s1")).toEqual({ tokensPerSecond: null, running: true });
    expect(speeds.has("c1")).toBe(false);
  });

  it("同一步先压缩后正式响应时，速率不被压缩整步排除", () => {
    const records = [
      record("step/start", 1, { step_id: "s1" }),
      record("model/request", 2, { step_id: "s1", purpose: "compaction" }),
      response(3, "s1", { input_tokens: 1, output_tokens: 5 }, { purpose: "compaction" }),
      record("model/request", 4, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      record("assistant/chunk", 5, { step_id: "s1", type: "text-delta", text: "a" }, "2026-12-10T00:00:01Z"),
      record("assistant/chunk", 6, { step_id: "s1", type: "text-delta", text: "b" }, "2026-12-10T00:00:03Z"),
      response(7, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:03Z"),
    ];
    expect(stepSpeeds(records).get("s1")).toEqual({ tokensPerSecond: 10, running: false });
  });

  it("step/end 让无 usage 的步收敛为无速率", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }),
      record("assistant/chunk", 2, { step_id: "s1", type: "text-delta", text: "a" }),
      record("step/end", 3, { step_id: "s1", stop_reason: "cancelled" }),
    ];
    expect(stepSpeeds(records).get("s1")).toEqual({ tokensPerSecond: null, running: false });
  });
});

describe("latestRate", () => {
  function chunk(seq: number, stepId: string, type: string, ts: string, text = "x"): EventRecord {
    return record("assistant/chunk", seq, { step_id: stepId, type, text }, ts);
  }

  it("取最近定稿步的总速率，不估算、不分列时 reasoning/text 为 null", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(2, "s1", "text-delta", "2026-12-10T00:00:01Z"),
      chunk(3, "s1", "text-delta", "2026-12-10T00:00:03Z"),
      response(4, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:03Z"),
    ];
    expect(latestRate(records)).toEqual({
      output: 10,
      reasoning: null,
      text: null,
      running: false,
      step_id: "s1",
    });
  });

  it("reasoning_tokens>0 且两类 delta 都有边界时分列", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(2, "s1", "reasoning-delta", "2026-12-10T00:00:00Z"),
      chunk(3, "s1", "reasoning-delta", "2026-12-10T00:00:01Z"),
      chunk(4, "s1", "text-delta", "2026-12-10T00:00:02Z"),
      chunk(5, "s1", "text-delta", "2026-12-10T00:00:04Z"),
      response(
        6,
        "s1",
        { input_tokens: 1, output_tokens: 10, reasoning_tokens: 4 },
        {},
        "2026-12-10T00:00:04Z",
      ),
    ];
    expect(latestRate(records)).toEqual({
      output: 3,
      reasoning: 4,
      text: 3,
      running: false,
      step_id: "s1",
    });
  });

  it("缺思考 delta 时只给总速率", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(2, "s1", "text-delta", "2026-12-10T00:00:01Z"),
      chunk(3, "s1", "text-delta", "2026-12-10T00:00:03Z"),
      response(
        4,
        "s1",
        { input_tokens: 1, output_tokens: 10, reasoning_tokens: 4 },
        {},
        "2026-12-10T00:00:03Z",
      ),
    ];
    expect(latestRate(records)).toMatchObject({ output: 5, reasoning: null, text: null });
  });

  it("流式中 running=true 且速率为 null", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }),
      chunk(2, "s1", "text-delta", "2026-12-10T00:00:01Z"),
    ];
    expect(latestRate(records)).toEqual({
      output: null,
      reasoning: null,
      text: null,
      running: true,
      step_id: "s1",
    });
  });

  it("取消/失败写 step/end 后收敛为无速率", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }),
      chunk(2, "s1", "text-delta", "2026-12-10T00:00:01Z"),
      record("step/end", 3, { step_id: "s1", stop_reason: "provider_error" }),
    ];
    expect(latestRate(records)).toEqual({
      output: null,
      reasoning: null,
      text: null,
      running: false,
      step_id: "s1",
    });
  });

  it("缺 chunk 时退化为 response.ts - request.ts", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      response(2, "s1", { input_tokens: 1, output_tokens: 10 }, {}, "2026-12-10T00:00:02Z"),
    ];
    expect(latestRate(records)?.output).toBe(5);
  });

  it("同一步的压缩记录不排除该步速率", () => {
    const records = [
      record("model/request", 1, { step_id: "s1", purpose: "compaction" }),
      response(2, "s1", { input_tokens: 1, output_tokens: 5 }, { purpose: "compaction" }),
      record("model/request", 3, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(4, "s1", "text-delta", "2026-12-10T00:00:01Z"),
      chunk(5, "s1", "text-delta", "2026-12-10T00:00:03Z"),
      response(6, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:03Z"),
    ];
    expect(latestRate(records)?.output).toBe(10);
  });

  it("无 usage 或 output=0 时没有速率", () => {
    expect(latestRate([])).toBeNull();
    expect(latestRate([record("model/request", 1, { step_id: "s1" })])).toMatchObject({
      output: null,
      running: true,
    });
    expect(
      latestRate([
        record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
        chunk(2, "s1", "text-delta", "2026-12-10T00:00:01Z"),
        response(3, "s1", { input_tokens: 1, output_tokens: 0 }, {}, "2026-12-10T00:00:01Z"),
      ])?.output,
    ).toBeNull();
  });
});

describe("sessionRate / rateRanges", () => {
  function chunk(seq: number, stepId: string, ts: string, text = "x"): EventRecord {
    return record("assistant/chunk", seq, { step_id: stepId, type: "text-delta", text }, ts);
  }

  it("会话总平均按步时长求和：30 tok ÷ (2s + 4s) = 5 tok/s", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(2, "s1", "2026-12-10T00:00:01Z"),
      chunk(3, "s1", "2026-12-10T00:00:03Z"),
      response(4, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:03Z"),
      record("model/request", 5, { step_id: "s2" }, "2026-12-10T00:00:03Z"),
      chunk(6, "s2", "2026-12-10T00:00:04Z"),
      chunk(7, "s2", "2026-12-10T00:00:08Z"),
      response(8, "s2", { input_tokens: 1, output_tokens: 10 }, {}, "2026-12-10T00:00:08Z"),
    ];
    expect(sessionRate(records)).toEqual({
      tokensPerSecond: 5,
      tokens: 30,
      seconds: 6,
      steps: 2,
      running: false,
    });
  });

  it("流式未定稿时标 running，但已定稿步仍给出可读均值", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(2, "s1", "2026-12-10T00:00:01Z"),
      chunk(3, "s1", "2026-12-10T00:00:03Z"),
      response(4, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:03Z"),
      record("model/request", 5, { step_id: "s2" }, "2026-12-10T00:00:04Z"),
      chunk(6, "s2", "2026-12-10T00:00:05Z"),
    ];
    expect(sessionRate(records)).toMatchObject({ tokensPerSecond: 10, running: true, steps: 1 });
  });

  it("按交互 seq 区间分桶，区间外的步不参与", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      chunk(2, "s1", "2026-12-10T00:00:01Z"),
      chunk(3, "s1", "2026-12-10T00:00:03Z"),
      response(4, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:03Z"),
      record("model/request", 10, { step_id: "s2" }, "2026-12-10T00:00:04Z"),
      chunk(11, "s2", "2026-12-10T00:00:04Z"),
      chunk(12, "s2", "2026-12-10T00:00:05Z"),
      response(13, "s2", { input_tokens: 1, output_tokens: 4 }, {}, "2026-12-10T00:00:05Z"),
      record("model/request", 20, { step_id: "s3" }, "2026-12-10T00:00:06Z"),
      chunk(21, "s3", "2026-12-10T00:00:06Z"),
      chunk(22, "s3", "2026-12-10T00:00:07Z"),
      response(23, "s3", { input_tokens: 1, output_tokens: 6 }, {}, "2026-12-10T00:00:07Z"),
    ];
    const rates = rateRanges(records, [
      { start: 1, end: 4 },
      { start: 10, end: 13 },
    ]);
    expect(rates[0]).toMatchObject({ tokensPerSecond: 10, tokens: 20 });
    expect(rates[1]).toMatchObject({ tokensPerSecond: 4, tokens: 4 });
    expect(rateRanges(records, [])).toEqual([]);
  });

  it("没有可算时长或 output=0 时不给数字，但不报错", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00Z"),
      response(2, "s1", { input_tokens: 1, output_tokens: 0 }, {}, "2026-12-10T00:00:00Z"),
    ];
    expect(sessionRate(records)).toMatchObject({ tokensPerSecond: null, running: false });
    expect(sessionRate([])).toMatchObject({ tokensPerSecond: null, steps: 0 });
  });
});

describe("sessionTtft", () => {
  function chunk(seq: number, stepId: string, ts: string, text = "x"): EventRecord {
    return record("assistant/chunk", seq, { step_id: stepId, type: "text-delta", text }, ts);
  }

  it("取已完成回合的均值：请求到首个 chunk 的墙钟差", () => {
    const records = [
      // s1：首块 300ms 到；后一块与响应更晚，但不影响 TTFT。
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00.000Z"),
      chunk(2, "s1", "2026-12-10T00:00:00.300Z"),
      chunk(3, "s1", "2026-12-10T00:00:02.000Z"),
      response(4, "s1", { input_tokens: 1, output_tokens: 20 }, {}, "2026-12-10T00:00:02.000Z"),
      // s2：首块 500ms 到。
      record("model/request", 5, { step_id: "s2" }, "2026-12-10T00:00:03.000Z"),
      chunk(6, "s2", "2026-12-10T00:00:03.500Z"),
      response(7, "s2", { input_tokens: 1, output_tokens: 10 }, {}, "2026-12-10T00:00:05.000Z"),
    ];
    expect(sessionTtft(records)).toEqual({ ms: 400, samples: 2, running: false });
  });

  it("未定稿的步只标 running，不把「首块还没到」算成 0", () => {
    const records = [
      record("model/request", 1, { step_id: "s1" }, "2026-12-10T00:00:00.000Z"),
      chunk(2, "s1", "2026-12-10T00:00:00.800Z"),
      response(3, "s1", { input_tokens: 1, output_tokens: 5 }, {}, "2026-12-10T00:00:01.000Z"),
      record("model/request", 4, { step_id: "s2" }, "2026-12-10T00:00:02.000Z"),
    ];
    expect(sessionTtft(records)).toEqual({ ms: 800, samples: 1, running: true });
  });

  it("缺请求时刻的步不进样本；没有样本时 ms 为 null", () => {
    const orphan = [
      chunk(1, "s1", "2026-12-10T00:00:00.500Z"),
      response(2, "s1", { input_tokens: 1, output_tokens: 5 }, {}, "2026-12-10T00:00:01.000Z"),
    ];
    expect(sessionTtft(orphan)).toEqual({ ms: null, samples: 0, running: false });
    expect(sessionTtft([])).toEqual({ ms: null, samples: 0, running: false });
  });

  it("文案：千位内按毫秒，过千换秒保留一位小数", () => {
    expect(ttftText(0)).toBe("0 ms");
    expect(ttftText(999)).toBe("999 ms");
    expect(ttftText(1000)).toBe("1.0 s");
    expect(ttftText(12_340)).toBe("12.3 s");
  });
});

describe("turnUsage", () => {
  function turnStart(seq: number, turnId: string): EventRecord {
    return record("turn/start", seq, { turn_id: turnId });
  }
  function stepStart(seq: number, stepId: string): EventRecord {
    return record("step/start", seq, { step_id: stepId });
  }
  function turnEnd(seq: number): EventRecord {
    return record("turn/end", seq, { stop_reason: "model_stop" });
  }

  it("按轮汇总等于成员步之和", () => {
    const records = [
      turnStart(0, "t1"),
      stepStart(1, "s1"),
      response(2, "s1", { input_tokens: 10, output_tokens: 3 }),
      stepStart(3, "s2"),
      response(4, "s2", { input_tokens: 20, output_tokens: 4 }),
      turnEnd(5),
      turnStart(6, "t2"),
      stepStart(7, "s3"),
      response(8, "s3", { input_tokens: 5, output_tokens: 6 }),
      turnEnd(9),
    ];
    const turns = turnUsage(records);
    expect(turns).toHaveLength(2);
    expect(turns[0]).toMatchObject({
      turn_id: "t1",
      index: 1,
      step_ids: ["s1", "s2"],
      total: { input_uncached: 30, cache_read: 0, cache_write: 0, output: 7 },
      complete: true,
    });
    expect(turns[1]).toMatchObject({
      turn_id: "t2",
      index: 2,
      total: { input_uncached: 5, cache_read: 0, cache_write: 0, output: 6 },
      complete: true,
    });
  });

  it("缺 usage 的轮标不完整，合计只含已报告步", () => {
    const turns = turnUsage([
      turnStart(0, "t1"),
      stepStart(1, "s1"),
      response(2, "s1", { input_tokens: 10, output_tokens: 3 }),
      stepStart(3, "s2"),
      turnEnd(4),
    ]);
    expect(turns[0]).toMatchObject({
      complete: false,
      total: { input_uncached: 10, cache_read: 0, cache_write: 0, output: 3 },
      steps: [{ step_id: "s1" }],
    });
    expect(turns[0].step_ids).toEqual(["s1", "s2"]);
  });

  it("同一步后写替换；压缩同键时被正式响应覆盖", () => {
    const turns = turnUsage([
      turnStart(0, "t1"),
      stepStart(1, "s1"),
      response(2, "s1", { input_tokens: 7, output_tokens: 2 }, { purpose: "compaction" }),
      response(3, "s1", { input_tokens: 10, output_tokens: 4 }),
      response(4, "s1", { input_tokens: 11, output_tokens: 5 }),
      turnEnd(5),
    ]);
    expect(turns[0].total).toEqual({ input_uncached: 11, cache_read: 0, cache_write: 0, output: 5 });
    expect(turns[0].steps).toHaveLength(1);
  });

  it("只有压缩响应的步按该步计入一次", () => {
    const turns = turnUsage([
      turnStart(0, "t1"),
      stepStart(1, "s1"),
      response(2, "s1", { input_tokens: 7, output_tokens: 2 }, { purpose: "compaction" }),
      turnEnd(3),
    ]);
    expect(turns[0].total).toEqual({ input_uncached: 7, cache_read: 0, cache_write: 0, output: 2 });
    expect(turns[0].complete).toBe(true);
  });

  it("没有 step/start 的轮不进行账单；孤步响应不归轮", () => {
    const turns = turnUsage([
      turnStart(0, "t1"),
      turnEnd(1),
      turnStart(2, "t2"),
      stepStart(3, "s1"),
      response(4, "orphan", { input_tokens: 99, output_tokens: 1 }),
    ]);
    expect(turns).toHaveLength(1);
    expect(turns[0].turn_id).toBe("t2");
    expect(turns[0].total).toEqual({ input_uncached: 0, cache_read: 0, cache_write: 0, output: 0 });
    expect(turns[0].complete).toBe(false);
  });
});

describe("usageCsv", () => {
  const report = collectUsage([
    response(1, "s1", { input_tokens: 10, output_tokens: 3 }),
    response(2, "s2", { input_tokens: 20, output_tokens: 4 }),
  ]);
  const turns = turnUsage([
    record("turn/start", 0, { turn_id: "t1" }),
    record("step/start", 1, { step_id: "s1" }),
    response(2, "s1", { input_tokens: 10, output_tokens: 3 }),
    record("turn/end", 3, { stop_reason: "model_stop" }),
  ]);

  it("固定八列，步→轮→总计", () => {
    const lines = usageCsv({ sessionId: "sess", report, turns }).split("\n");
    expect(lines[0]).toBe(
      "scope,id,index,input_uncached,cache_read,cache_write,output,reasoning",
    );
    expect(lines).toHaveLength(1 + 2 + 1 + 1);
    expect(lines[1]).toBe("step,s1,1,10,0,0,3,0");
    expect(lines[2]).toBe("step,s2,2,20,0,0,4,0");
    expect(lines[3]).toBe("turn,t1,1,10,0,0,3,0");
    expect(lines[4]).toBe("total,sess,,30,0,0,7,0");
  });

  it("总计取步行之和，不取轮和", () => {
    const lines = usageCsv({ sessionId: "sess", report, turns }).split("\n");
    expect(lines[lines.length - 1]).toBe("total,sess,,30,0,0,7,0");
  });

  it("id 含逗号或引号时按 RFC 4180 转义", () => {
    const awkward = collectUsage([response(1, 'a,b"c', { input_tokens: 1, output_tokens: 1 })]);
    const line = usageCsv({ sessionId: 'x,y"z', report: awkward, turns: [] }).split("\n")[1];
    expect(line).toBe('step,"a,b""c",1,1,0,0,1,0');
    const total = usageCsv({ sessionId: 'x,y"z', report: awkward, turns: [] }).split("\n")[2];
    expect(total).toBe('total,"x,y""z",,1,0,0,1,0');
  });
});

describe("统计行派生（轮计数 / 四桶合计 / 缓存命中率）", () => {
  it("轮按 turn_id 去重，缺字段按出现顺序编号", () => {
    expect(
      turnCount([
        record("turn/start", 1, { turn_id: "t1" }),
        record("turn/start", 2, { turn_id: "t2" }),
        record("turn/start", 3, { turn_id: "t1" }),
      ]),
    ).toBe(2);
    expect(
      turnCount([
        record("turn/start", 1, {}),
        record("turn/start", 2, {}),
        record("turn/start", 3, { turn_id: "" }),
      ]),
    ).toBe(3);
    expect(turnCount([])).toBe(0);
  });

  it("四桶合计只加四个桶", () => {
    expect(usageSum({ input_uncached: 1, cache_read: 2, cache_write: 3, output: 4 })).toBe(10);
  });

  it("消耗文案：千位内原样、万位内带逗号、再大用 k/m", () => {
    expect(formatTokens(0)).toBe("0 tokens");
    expect(formatTokens(999)).toBe("999 tokens");
    expect(formatTokens(1234)).toBe("1,234 tokens");
    expect(formatTokens(9999)).toBe("9,999 tokens");
    expect(formatTokens(12_300)).toBe("12.3k tokens");
    expect(formatTokens(20_000)).toBe("20k tokens");
    expect(formatTokens(1_500_000)).toBe("1.5m tokens");
  });

  it("轮 usage 挂到 seq 区间：助手消息按所在轮取消耗", () => {
    const records = [
      record("turn/start", 0, { turn_id: "t1" }),
      record("step/start", 1, { step_id: "s1" }),
      record("model/response", 2, {
        step_id: "s1",
        usage: { input_tokens: 10, cache_read_tokens: 5, output_tokens: 7 },
      }),
      record("turn/end", 3, { steps: 1, tool_calls: 0 }),
      record("turn/start", 4, { turn_id: "t2" }),
      record("step/start", 5, { step_id: "s2" }),
      record("model/response", 6, { step_id: "s2", usage: { input_tokens: 3, output_tokens: 2 } }),
    ];
    const ranges = turnUsageRanges(records);
    expect(ranges.map((range) => [range.start, range.end])).toEqual([
      [0, 3],
      [4, 6],
    ]);
    expect(usageSum(turnUsageAt(ranges, 2)!.total)).toBe(22);
    expect(usageSum(turnUsageAt(ranges, 6)!.total)).toBe(5);
    expect(turnUsageAt(ranges, -1)).toBeNull();
  });

  it("缓存命中率保留 1 位小数，分母为 0 记 0.0%", () => {
    expect(cacheHitRateText({ input_uncached: 10, cache_read: 20, cache_write: 3, output: 5 })).toBe(
      "60.6%",
    );
    expect(cacheHitRateText({ input_uncached: 0, cache_read: 0, cache_write: 0, output: 5 })).toBe(
      "0.0%",
    );
    expect(cacheHitRateText({ input_uncached: 0, cache_read: 5, cache_write: 0, output: 0 })).toBe(
      "100.0%",
    );
  });
});
