// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import SchedulesPanel from "../../src/components/SchedulesPanel";
import SessionSidebar from "../../src/components/SessionSidebar";
import { useAppStore } from "../../src/stores/app";
import type { ScheduleTask } from "../../src/core/schedules";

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
  last_run: { at: "2026-12-18T01:00:05+00:00", result: "success", reason: "", session_id: "s1" },
  consecutive_failures: 0,
  paused_reason: null,
};

interface Call {
  url: string;
  method: string;
  body: unknown;
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** 记录 `/api` 调用并按路径分派响应；判据钉「请求次数 + 方法 + 体」。 */
function stubFetch(handler: (url: string, init: RequestInit) => Response): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init: RequestInit = {}) => {
      calls.push({
        url: input,
        method: init.method ?? "GET",
        body: typeof init.body === "string" ? JSON.parse(init.body) : null,
      });
      return Promise.resolve(handler(input, init));
    }),
  );
  return calls;
}

function reset(): void {
  useAppStore.setState({
    schedules: [],
    schedulesError: null,
    schedulesOpen: false,
    providers: [],
    health: null,
  });
}

beforeEach(reset);
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("SchedulesPanel", () => {
  it("挂载即拉一次，行显示下次运行与最近结果", async () => {
    const calls = stubFetch((url) => {
      if (url === "/api/schedules") return json({ schedules: [TASK] });
      return json({}, 404);
    });
    render(<SchedulesPanel />);

    const row = await screen.findByTestId("schedule-row-t1");
    expect(row.textContent).toContain("每日简报");
    expect(screen.getByTestId("schedule-next-t1").textContent).toContain("下次运行：");
    expect(screen.getByTestId("schedule-result-t1").textContent).toBe("最近一次：成功");
    expect(screen.getByTestId("schedules-notice").textContent).toContain("睡眠");
    expect(calls.filter((call) => call.method === "GET")).toHaveLength(1);
  });

  it("启停只发一次 PATCH 且只换这一行", async () => {
    const calls = stubFetch((url, init) => {
      if (url === "/api/schedules" && (init.method ?? "GET") === "GET") {
        return json({ schedules: [TASK] });
      }
      if (url === "/api/schedules/t1" && init.method === "PATCH") {
        return json({ ...TASK, enabled: false });
      }
      return json({}, 404);
    });
    render(<SchedulesPanel />);
    const toggle = (await screen.findByTestId("schedule-toggle-t1")) as HTMLInputElement;
    expect(toggle.checked).toBe(true);
    fireEvent.click(toggle);

    await waitFor(() => expect(calls.some((call) => call.method === "PATCH")).toBe(true));
    expect(calls.filter((call) => call.method === "GET")).toHaveLength(1);
    const patch = calls.find((call) => call.method === "PATCH");
    expect(patch?.body).toEqual({ enabled: false });
    await waitFor(() =>
      expect((screen.getByTestId("schedule-toggle-t1") as HTMLInputElement).checked).toBe(false),
    );
  });

  it("新建走表单校验与 POST，权限默认全关", async () => {
    const calls = stubFetch((url, init) => {
      if (url === "/api/schedules" && (init.method ?? "GET") === "GET") {
        return json({ schedules: [] });
      }
      if (url === "/api/schedules" && init.method === "POST") {
        return json({ ...TASK, id: "t2", name: "新任务" }, 201);
      }
      return json({}, 404);
    });
    render(<SchedulesPanel />);
    await screen.findByTestId("schedules-empty");

    fireEvent.click(screen.getByTestId("schedule-new"));
    fireEvent.change(screen.getByTestId("schedule-name"), { target: { value: "新任务" } });
    fireEvent.change(screen.getByTestId("schedule-prompt"), { target: { value: "跑一下" } });
    fireEvent.change(screen.getByTestId("schedule-workspace"), { target: { value: "/w" } });
    fireEvent.change(screen.getByTestId("schedule-kind"), { target: { value: "interval" } });
    fireEvent.change(screen.getByTestId("schedule-expression"), { target: { value: "15m" } });
    fireEvent.click(screen.getByTestId("schedule-save"));

    await waitFor(() => expect(calls.some((call) => call.method === "POST")).toBe(true));
    const post = calls.find((call) => call.method === "POST");
    expect(post?.body).toMatchObject({
      name: "新任务",
      prompt: "跑一下",
      kind: "interval",
      expression: "15m",
      workspace: "/w",
      permissions: { danger_full_access: false, auto_approval: false, network: false },
    });
    await screen.findByTestId("schedule-row-t2");
  });

  it("编辑回填表单并只发一次 PATCH", async () => {
    const calls = stubFetch((url, init) => {
      if (url === "/api/schedules" && (init.method ?? "GET") === "GET") {
        return json({ schedules: [TASK] });
      }
      if (url === "/api/schedules/t1" && init.method === "PATCH") {
        return json({ ...TASK, name: "改名后的任务" });
      }
      return json({}, 404);
    });
    render(<SchedulesPanel />);
    fireEvent.click(await screen.findByTestId("schedule-edit-t1"));
    expect((screen.getByTestId("schedule-name") as HTMLInputElement).value).toBe("每日简报");
    fireEvent.change(screen.getByTestId("schedule-name"), { target: { value: "改名后的任务" } });
    fireEvent.click(screen.getByTestId("schedule-save"));

    await waitFor(() => expect(calls.some((call) => call.method === "PATCH")).toBe(true));
    const patch = calls.find((call) => call.method === "PATCH");
    expect(patch?.url).toBe("/api/schedules/t1");
    expect(patch?.body).toMatchObject({ name: "改名后的任务", expression: "0 9 * * *" });
    await screen.findByText("改名后的任务");
    expect(screen.queryByTestId("schedule-form")).toBeNull();
  });

  it("删除只发一次 DELETE 并移除该行", async () => {
    const calls = stubFetch((url, init) => {
      if (url === "/api/schedules" && (init.method ?? "GET") === "GET") {
        return json({ schedules: [TASK] });
      }
      if (url === "/api/schedules/t1" && init.method === "DELETE") {
        return json({ id: "t1" });
      }
      return json({}, 404);
    });
    render(<SchedulesPanel />);
    fireEvent.click(await screen.findByTestId("schedule-delete-t1"));
    await waitFor(() => expect(screen.queryByTestId("schedule-row-t1")).toBeNull());
    expect(calls.filter((call) => call.method === "DELETE")).toHaveLength(1);
  });

  it("必填缺失时不发请求", async () => {
    const calls = stubFetch((url) => {
      if (url === "/api/schedules") return json({ schedules: [] });
      return json({}, 404);
    });
    render(<SchedulesPanel />);
    await screen.findByTestId("schedules-empty");
    fireEvent.click(screen.getByTestId("schedule-new"));
    fireEvent.click(screen.getByTestId("schedule-save"));
    expect(screen.getByTestId("schedule-form-error").textContent).toBe("名称不能为空");
    expect(calls.filter((call) => call.method === "POST")).toHaveLength(0);
  });

  it("打开危险权限显示明确警示", async () => {
    stubFetch((url) => {
      if (url === "/api/schedules") return json({ schedules: [] });
      return json({}, 404);
    });
    render(<SchedulesPanel />);
    await screen.findByTestId("schedules-empty");
    fireEvent.click(screen.getByTestId("schedule-new"));
    fireEvent.click(screen.getByTestId("schedule-permission-danger_full_access"));
    fireEvent.click(screen.getByTestId("schedule-permission-auto_approval"));
    const warnings = screen.getAllByTestId("schedule-warning").map((node) => node.textContent);
    expect(warnings).toHaveLength(2);
    expect(warnings[0]).toContain("完全访问");
    expect(warnings[1]).toContain("自动批准");
  });

  it("宿主报错时显示 schedules-error 且保留列表", async () => {
    let attempt = 0;
    stubFetch((url) => {
      if (url !== "/api/schedules") return json({}, 404);
      attempt += 1;
      return attempt === 1
        ? json({ schedules: [TASK] })
        : json({ error: { code: "INTERNAL", detail: "坏了" } }, 500);
    });
    render(<SchedulesPanel />);
    await screen.findByTestId("schedule-row-t1");
    await useAppStore.getState().loadSchedules();
    await waitFor(() =>
      expect(screen.getByTestId("schedules-error").textContent).toContain("INTERNAL"),
    );
    expect(screen.getByTestId("schedule-row-t1")).toBeTruthy();
  });
});

describe("能力门控", () => {
  it("capabilities.schedules 缺失时不显示入口", () => {
    useAppStore.setState({
      health: {
        protocol: 1,
        capabilities: {
          allow_danger_full_access: false,
          allow_auto_approval: false,
          max_sessions: 4,
          queue_depth: 1,
          approval_timeout_seconds: 300,
        },
      },
    });
    render(<SessionSidebar />);
    expect(screen.queryByTestId("schedules-open")).toBeNull();
  });

  it("capabilities.schedules 为上限条数时显示入口并打开面板", async () => {
    stubFetch((url) => {
      if (url === "/api/schedules") return json({ schedules: [] });
      return json({}, 404);
    });
    useAppStore.setState({
      health: {
        protocol: 1,
        capabilities: {
          allow_danger_full_access: false,
          allow_auto_approval: false,
          max_sessions: 4,
          queue_depth: 1,
          approval_timeout_seconds: 300,
          schedules: 20,
        },
      },
    });
    render(<SessionSidebar />);
    fireEvent.click(screen.getByTestId("schedules-open"));
    await screen.findByTestId("schedules-dialog");
    await screen.findByTestId("schedules-empty");
  });
});
