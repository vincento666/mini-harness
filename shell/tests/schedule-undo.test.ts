// @vitest-environment jsdom
/**
 * 结果态单行撤销（`undoSchedulePlanRow`）：
 * - create / update / delete 三种行按**写前完整前像**补偿写（前像缺失拒绝撤销、不写默认值）；
 * - 撤销后进入「已撤销」态：按钮禁用、不可重复补偿（再次调用不发任何写请求）。
 * 这里直接挂 store 的 `undoSchedulePlanRow`，fetch 桩按 URL 分流并记录全部调用。
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SchedulePlanView } from "../src/core/schedule-card";
import { useAppStore } from "../src/stores/app";

const SESSION = "s1";
const PLAN = "PL-1";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

type Call = { url: string; method: string; body?: Record<string, unknown> };
let calls: Call[] = [];
let currentPlan: SchedulePlanView;

/** 完整前像（workbench 条目全字段）：撤销要按它逐字段还原。 */
const fullBefore = {
  id: "T9",
  title: "旧标题",
  kind: "task",
  projectId: "p1",
  status: "planned",
  plainDate: "2026-12-26",
  endsDate: "2026-12-27",
  startsAt: "09:00",
  endsAt: "10:00",
  estimatedMinutes: 45,
  assigneeId: "m1",
  timelineRank: "a0",
  refTaskId: "T1",
  version: 3,
};

function planWith(rows: SchedulePlanView["rows"]): SchedulePlanView {
  return { plan_id: PLAN, status: "executed", round: 1, expires_at: "2026-12-31T12:00:00+00:00", rows };
}

function stubFetch(
  handlers: {
    onSchedule?: (call: Call) => Response | undefined;
    onPlan?: () => Response;
    onUndone?: () => Response;
  } = {},
) {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      const rawBody = typeof init?.body === "string" ? init.body : undefined;
      const call: Call = { url, method, ...(rawBody === undefined ? {} : { body: JSON.parse(rawBody) as Record<string, unknown> }) };
      calls.push(call);
      if (url.startsWith("/api/schedule/")) {
        const reply = handlers.onSchedule?.(call);
        return Promise.resolve(reply ?? json({ item: { ...fullBefore } }, 200));
      }
      if (url.endsWith(`/api/sessions/${SESSION}/schedule-plans/${PLAN}`) && method === "GET") {
        return Promise.resolve(handlers.onPlan?.() ?? json(currentPlan));
      }
      if (url.endsWith(`/api/sessions/${SESSION}/schedule-plans/${PLAN}/rows/r1/undone`) && method === "POST") {
        return Promise.resolve(handlers.onUndone?.() ?? json({ undone: true }));
      }
      return Promise.resolve(json({ error: "unexpected" }, 500));
    }),
  );
}

beforeEach(() => {
  calls = [];
  localStorage.clear();
  useAppStore.setState({ currentSessionId: SESSION, schedulePlans: {}, interactionError: null });
});

afterEach(() => {
  vi.unstubAllGlobals();
  useAppStore.setState({ currentSessionId: null, schedulePlans: {}, interactionError: null });
});

describe("undoSchedulePlanRow", () => {
  it("create 行撤销：删掉写出来的条目 → 标已撤销 → 结果态行变 undone", async () => {
    const row = {
      row_id: "r1",
      op: "create" as const,
      target_id: null,
      display: { title: "新任务", projectId: "p1", op: "create" as const, before: null, after: { plainDate: "2026-12-28", startsAt: "10:00", endsAt: "11:00" } },
      // 真实内核形状：create 无既有条目可快照 → result 只有 actual，没有 before 键
      result: { attempts: 1, succeeded: true, actual: { item_id: "NEW-1", title: "新任务", kind: "task", projectId: "p1", plainDate: "2026-12-28" } },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    // 撤销后重取的计划：该行已 undone
    const undonePlan = planWith([{ ...row, result: { ...row.result, undone: true } }]);
    stubFetch({
      onPlan: () => json(undonePlan),
      onSchedule: (call) => {
        if (call.url.endsWith("/api/schedule/items/NEW-1") && call.method === "DELETE") {
          return json({ deleted: true, id: "NEW-1" });
        }
        return undefined;
      },
    });

    const result = await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1");

    expect(result).toBe("ok");
    const scheduleCalls = calls.filter((c) => c.url.startsWith("/api/schedule/"));
    expect(scheduleCalls).toHaveLength(1);
    expect(scheduleCalls[0]).toMatchObject({ url: "/api/schedule/items/NEW-1", method: "DELETE" });
    expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/rows/r1/undone"))).toBe(true);
    expect(useAppStore.getState().schedulePlans[PLAN]?.rows[0]?.result?.undone).toBe(true);
    // 已撤销：再次撤销被拒绝，且不发任何写请求（不可重复补偿）
    const before = calls.length;
    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("error");
    expect(calls.slice(before).filter((c) => c.method === "DELETE" || c.method === "PUT" || c.method === "POST")).toEqual([]);
  });

  it("update 行撤销：按完整前像写回（含 assigneeId/timelineRank/status，不写默认值 null）", async () => {
    const row = {
      row_id: "r1",
      op: "update" as const,
      target_id: "T9",
      display: { title: "旧标题", projectId: "p1", op: "update" as const, before: { plainDate: "2026-12-26", startsAt: "09:00", endsAt: "10:00" }, after: { plainDate: "2026-12-29" } },
      result: { attempts: 1, succeeded: true, actual: { id: "T9", plainDate: "2026-12-29" }, before: fullBefore },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    stubFetch({
      onSchedule: (call) => {
        if (call.url.endsWith("/api/schedule/items/T9") && call.method === "PUT") {
          return json({ item: { ...fullBefore } });
        }
        return undefined;
      },
    });

    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("ok");

    const put = calls.find((c) => c.url.endsWith("/api/schedule/items/T9") && c.method === "PUT");
    expect(put).toBeDefined();
    // 写回体只含 workbench PUT 认得的可写字段（不带 id/version 等元字段），按前像原值写回
    expect(put?.body).toEqual({
      title: "旧标题",
      kind: "task",
      projectId: "p1",
      status: "planned",
      plainDate: "2026-12-26",
      endsDate: "2026-12-27",
      startsAt: "09:00",
      endsAt: "10:00",
      estimatedMinutes: 45,
      assigneeId: "m1",
      timelineRank: "a0",
    });
    expect(put?.body).not.toHaveProperty("id");
    expect(put?.body).not.toHaveProperty("version");
    expect(put?.body).not.toHaveProperty("schemaVersion");
    expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/rows/r1/undone"))).toBe(true);
  });

  it("delete 行撤销：按前像重建（id/kind/title/projectId/全字段）", async () => {
    const row = {
      row_id: "r1",
      op: "delete" as const,
      target_id: "T9",
      display: { title: "旧标题", projectId: "p1", op: "delete" as const, before: { plainDate: "2026-12-26", startsAt: "09:00", endsAt: "10:00", kind: "task" }, after: {} },
      result: { attempts: 1, succeeded: true, actual: { id: "T9" }, before: fullBefore },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    stubFetch({
      onSchedule: (call) => {
        if (call.url.endsWith("/api/schedule/items") && call.method === "POST") {
          return json({ item: { ...fullBefore } }, 201);
        }
        return undefined;
      },
    });

    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("ok");

    const post = calls.find((c) => c.url.endsWith("/api/schedule/items") && c.method === "POST");
    expect(post).toBeDefined();
    expect(post?.body).toMatchObject({
      id: "T9",
      title: "旧标题",
      kind: "task",
      projectId: "p1",
      status: "planned",
      plainDate: "2026-12-26",
      endsDate: "2026-12-27",
      startsAt: "09:00",
      endsAt: "10:00",
      estimatedMinutes: 45,
      assigneeId: "m1",
      timelineRank: "a0",
      refTaskId: "T1",
    });
  });

  it("前像缺失：拒绝撤销并明确提示，不对未知字段写 null 或默认值，不发任何写请求", async () => {
    const row = {
      row_id: "r1",
      op: "update" as const,
      target_id: "T9",
      display: { title: "旧标题", projectId: "p1", op: "update" as const, before: { plainDate: "2026-12-26", startsAt: "09:00", endsAt: "10:00" }, after: { plainDate: "2026-12-29" } },
      result: { attempts: 1, succeeded: true, actual: { id: "T9", plainDate: "2026-12-29" } },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    stubFetch();

    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("error");

    expect(useAppStore.getState().interactionError).toContain("缺少写前快照");
    const writes = calls.filter((c) => c.method === "PUT" || c.method === "DELETE" || c.method === "POST");
    expect(writes).toEqual([]);
    // 也没有标 undone（撤销没发生）
    expect(calls.some((c) => c.url.endsWith("/undone"))).toBe(false);
  });

  it("前像不完整（delete 行缺 kind/title/projectId）：拒绝重建并提示，不发写请求", async () => {
    const row = {
      row_id: "r1",
      op: "delete" as const,
      target_id: "T9",
      display: { title: "旧标题", projectId: "p1", op: "delete" as const, before: { plainDate: "2026-12-26", startsAt: "09:00", endsAt: "10:00", kind: "task" }, after: {} },
      result: { attempts: 1, succeeded: true, actual: { id: "T9" }, before: { plainDate: "2026-12-26" } },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    stubFetch();

    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("error");
    expect(useAppStore.getState().interactionError).toContain("前像不完整");
    expect(calls.filter((c) => c.method === "PUT" || c.method === "POST" || c.method === "DELETE")).toEqual([]);
  });

  it("update 行前像不完整（前端像只有 1 个字段 / 空对象）：拒绝撤销并提示，不发 PUT、不标 undone", async () => {
    for (const partial of [{}, { plainDate: "2026-12-26" }, { ...fullBefore, title: undefined }, { ...fullBefore, startsAt: "09:00", endsAt: undefined }]) {
      const row = {
        row_id: "r1",
        op: "update" as const,
        target_id: "T9",
        display: { title: "旧标题", projectId: "p1", op: "update" as const, before: { plainDate: "2026-12-26" }, after: { plainDate: "2026-12-29" } },
        result: { attempts: 1, succeeded: true, actual: { id: "T9", plainDate: "2026-12-29" }, before: partial },
      };
      currentPlan = planWith([row]);
      useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan }, interactionError: null });
      calls = [];
      stubFetch();

      expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("error");
      expect(useAppStore.getState().interactionError).toContain("前像不完整");
      expect(calls.filter((c) => c.method === "PUT" || c.method === "POST" || c.method === "DELETE")).toEqual([]);
      expect(calls.some((c) => c.url.endsWith("/undone"))).toBe(false);
      // 没有进入「已撤销」态：行仍是未撤销
      expect(useAppStore.getState().schedulePlans[PLAN]?.rows[0]?.result?.undone).toBeUndefined();
    }
  });

  it("update 行撤销：前像里没值、但这次写动过的字段显式写 null 清空（没写过的字段不写 null）", async () => {
    const beforeNoTime = { ...fullBefore, plainDate: undefined, startsAt: undefined, endsAt: undefined, endsDate: undefined, assigneeId: undefined };
    const row = {
      row_id: "r1",
      op: "update" as const,
      target_id: "T9",
      display: { title: "旧标题", projectId: "p1", op: "update" as const, before: { plainDate: "2026-12-26" }, after: { plainDate: "2026-12-29", assigneeId: "m2" } },
      write: { plainDate: "2026-12-29", assigneeId: "m2" },
      result: { attempts: 1, succeeded: true, actual: { id: "T9", plainDate: "2026-12-29", assigneeId: "m2" }, before: beforeNoTime },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    stubFetch({
      onSchedule: (call) => {
        if (call.url.endsWith("/api/schedule/items/T9") && call.method === "PUT") return json({ item: { ...fullBefore } });
        return undefined;
      },
    });

    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("ok");
    const put = calls.find((c) => c.url.endsWith("/api/schedule/items/T9") && c.method === "PUT");
    // 被写动过且前像没有 → 显式清空
    expect(put?.body?.plainDate).toBeNull();
    expect(put?.body?.assigneeId).toBeNull();
    // 没被写动过且前像没有 → 不带这个键（不写 null）
    expect(put?.body).not.toHaveProperty("endsDate");
    expect(put?.body).not.toHaveProperty("startsAt");
    // 前像有值的字段仍按原值写回
    expect(put?.body?.title).toBe("旧标题");
    expect(put?.body?.timelineRank).toBe("a0");
  });

  it("尚未写入（succeeded=false）的行不能撤销", async () => {
    const row = {
      row_id: "r1",
      op: "create" as const,
      target_id: null,
      display: { title: "新任务", projectId: "p1", op: "create" as const, before: null, after: { plainDate: "2026-12-28" } },
      // 真实形状：create 行没有 before
      result: { attempts: 1, succeeded: false },
    };
    currentPlan = planWith([row]);
    useAppStore.setState({ schedulePlans: { [PLAN]: currentPlan } });
    stubFetch();

    expect(await useAppStore.getState().undoSchedulePlanRow(PLAN, "r1")).toBe("error");
    expect(calls).toEqual([]);
  });
});
