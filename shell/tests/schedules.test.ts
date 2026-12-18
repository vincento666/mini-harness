import { describe, expect, it } from "vitest";
import {
  NO_PERMISSIONS,
  defaultTimezone,
  draftProblem,
  localTime,
  permissionWarnings,
  resultLabel,
  scheduleLimit,
  scheduleSummary,
  translateReason,
  type ScheduleDraft,
} from "../src/core/schedules";

function draft(overrides: Partial<ScheduleDraft> = {}): ScheduleDraft {
  return {
    name: "每日简报",
    prompt: "汇总",
    kind: "cron",
    expression: "0 9 * * *",
    timezone: "Asia/Shanghai",
    workspace: "/w",
    provider_id: "",
    permissions: NO_PERMISSIONS,
    ...overrides,
  };
}

describe("scheduleLimit", () => {
  it("只把正整数当能力上限", () => {
    expect(scheduleLimit(20)).toBe(20);
    expect(scheduleLimit(1)).toBe(1);
    expect(scheduleLimit(undefined)).toBe(0);
    expect(scheduleLimit(0)).toBe(0);
    expect(scheduleLimit(-3)).toBe(0);
    expect(scheduleLimit(1.5)).toBe(0);
  });
});

describe("scheduleSummary", () => {
  it("固定间隔译成中文", () => {
    expect(scheduleSummary("interval", "15m", "UTC")).toBe("每 15 分钟");
    expect(scheduleSummary("interval", "2h", "UTC")).toBe("每 2 小时");
    expect(scheduleSummary("interval", "90s", "UTC")).toBe("每 90 秒");
  });

  it("cron 原样带时区", () => {
    expect(scheduleSummary("cron", "0 9 * * *", "Asia/Shanghai")).toBe(
      "cron 0 9 * * * · Asia/Shanghai",
    );
  });
});

describe("resultLabel", () => {
  it("三种结果与原因", () => {
    expect(resultLabel(null)).toBe("还没有运行过");
    expect(
      resultLabel({ at: "2026-12-18T01:00:00+00:00", result: "success", reason: "", session_id: "s" }),
    ).toBe("成功");
    expect(
      resultLabel({
        at: "2026-12-18T01:00:00+00:00",
        result: "failure",
        reason: "PROVIDER_ERROR",
        session_id: "s",
      }),
    ).toBe("失败：PROVIDER_ERROR");
    expect(
      resultLabel({
        at: "2026-12-18T01:00:00+00:00",
        result: "skipped",
        reason: "previous_run_running",
        session_id: "",
      }),
    ).toBe("跳过：上一次运行尚未结束");
  });

  it("跳过原因有中文，未知原因原样显示", () => {
    expect(translateReason("another_task_running")).toBe("另一个任务正在运行");
    expect(translateReason("SOMETHING_NEW")).toBe("SOMETHING_NEW");
  });
});

describe("localTime", () => {
  it("空值与坏值", () => {
    expect(localTime(null)).toBe("—");
    expect(localTime("")).toBe("—");
    expect(localTime("not-a-date")).toBe("not-a-date");
  });

  it("UTC ISO 转成本地时间文本", () => {
    const text = localTime("2026-12-18T01:00:00+00:00");
    expect(text).not.toBe("—");
    expect(text).toContain("2026");
  });
});

describe("draftProblem", () => {
  it("必填项逐条报", () => {
    expect(draftProblem(draft())).toBeNull();
    expect(draftProblem(draft({ name: " " }))).toBe("名称不能为空");
    expect(draftProblem(draft({ prompt: "" }))).toBe("任务内容不能为空");
    expect(draftProblem(draft({ expression: "" }))).toBe("表达式不能为空");
    expect(draftProblem(draft({ timezone: " " }))).toBe("时区不能为空");
    expect(draftProblem(draft({ workspace: "" }))).toBe("工作目录不能为空");
  });
});

describe("permissionWarnings", () => {
  it("默认无警示，逐项打开逐项警示", () => {
    expect(permissionWarnings(NO_PERMISSIONS)).toEqual([]);
    const all = permissionWarnings({
      danger_full_access: true,
      auto_approval: true,
      network: true,
    });
    expect(all).toHaveLength(3);
    expect(all[0]).toContain("完全访问");
    expect(all[1]).toContain("自动批准");
    expect(all[2]).toContain("联网");
  });
});

describe("defaultTimezone", () => {
  it("给一个非空时区名", () => {
    expect(defaultTimezone()).not.toBe("");
  });
});
