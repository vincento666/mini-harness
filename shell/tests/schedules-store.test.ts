// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "../src/stores/app";
import type { ScheduleTask } from "../src/core/schedules";

const TASK: ScheduleTask = {
  id: "t1",
  name: "每日简报",
  prompt: "汇总今天的变更",
  kind: "cron",
  expression: "0 9 * * *",
  timezone: "Asia/Shanghai",
  workspace: "/w",
  provider_id: "",
  permissions: { danger_full_access: false, auto_approval: false, network: false },
  enabled: true,
  created_at: "2026-12-18T00:00:00+00:00",
  next_run_at: "2026-12-19T01:00:00+00:00",
  last_run: null,
  consecutive_failures: 0,
  paused_reason: null,
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function stubFetch(handler: (url: string, init: RequestInit) => Response): string[] {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init: RequestInit = {}) => {
      calls.push(`${init.method ?? "GET"} ${input}`);
      return Promise.resolve(handler(input, init));
    }),
  );
  return calls;
}

beforeEach(() => {
  useAppStore.setState({
    schedules: [],
    schedulesError: null,
    schedulesOpen: false,
    phase: "ready",
    tokenInvalid: false,
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("schedules store", () => {
  it("loadSchedules 写入列表", async () => {
    stubFetch(() => json({ schedules: [TASK] }));
    await useAppStore.getState().loadSchedules();
    expect(useAppStore.getState().schedules).toEqual([TASK]);
    expect(useAppStore.getState().schedulesError).toBeNull();
  });

  it("loadSchedules 失败保留旧列表并记错误", async () => {
    useAppStore.setState({ schedules: [TASK] });
    stubFetch(() => json({ error: { code: "INTERNAL", detail: "坏了" } }, 500));
    await useAppStore.getState().loadSchedules();
    expect(useAppStore.getState().schedules).toEqual([TASK]);
    expect(useAppStore.getState().schedulesError).toContain("INTERNAL");
  });

  it("createSchedule 追加一行", async () => {
    const created = { ...TASK, id: "t2", name: "新任务" };
    stubFetch(() => json(created, 201));
    const ok = await useAppStore.getState().createSchedule({
      name: "新任务",
      prompt: "跑一下",
      kind: "interval",
      expression: "15m",
      timezone: "UTC",
      workspace: "/w",
      provider_id: "",
      permissions: { danger_full_access: false, auto_approval: false, network: false },
    });
    expect(ok).toBe(true);
    expect(useAppStore.getState().schedules.map((task) => task.id)).toEqual(["t2"]);
  });

  it("patchSchedule 只替换命中的那一行", async () => {
    const other = { ...TASK, id: "t2", name: "另一个" };
    useAppStore.setState({ schedules: [TASK, other] });
    stubFetch(() => json({ ...TASK, enabled: false }));
    const ok = await useAppStore.getState().patchSchedule("t1", { enabled: false });
    expect(ok).toBe(true);
    const [first, second] = useAppStore.getState().schedules;
    expect(first.enabled).toBe(false);
    expect(second).toEqual(other);
  });

  it("removeSchedule 移除一行", async () => {
    useAppStore.setState({ schedules: [TASK] });
    stubFetch(() => json({ id: "t1" }));
    const ok = await useAppStore.getState().removeSchedule("t1");
    expect(ok).toBe(true);
    expect(useAppStore.getState().schedules).toEqual([]);
  });

  it("401 清 token 并回到 no-token", async () => {
    stubFetch(() => json({ error: { code: "UNAUTHORIZED", detail: "没有令牌" } }, 401));
    const ok = await useAppStore.getState().loadSchedules();
    expect(ok).toBeUndefined();
    expect(useAppStore.getState().phase).toBe("no-token");
    expect(useAppStore.getState().tokenInvalid).toBe(true);
  });
});
