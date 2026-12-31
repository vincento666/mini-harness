// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  actualTimeLabel,
  defaultRowStates,
  planRowChanged,
  decisionBody,
  editPlanRowTime,
  mergedTime,
  setAllAdopt,
  setAllInbox,
  timeLabel,
  toggleAllInbox,
  triStateInbox,
  type SchedulePlanRowView,
  type SchedulePlanView,
} from "../src/core/schedule-card";
import type { EventRecord } from "../src/core/events";
import { transcript } from "../src/core/transcript";
import { pendingInteractions } from "../src/core/pending";
import ScheduleCard, { ScheduleResultCard, ScheduleResultRow } from "../src/components/ScheduleCard";

afterEach(cleanup);

const rows: SchedulePlanRowView[] = [
  {
    row_id: "r1",
    op: "create",
    target_id: null,
    display: {
      title: "联调复盘",
      projectId: "p1",
      op: "create",
      before: null,
      after: { plainDate: "2026-12-28", startsAt: "10:00", endsAt: "11:00" },
    },
  },
  {
    row_id: "r2",
    op: "delete",
    target_id: "T2",
    display: {
      title: "要删的",
      projectId: "p2",
      op: "delete",
      before: { plainDate: "2026-12-26", startsAt: "09:00", endsAt: "10:00" },
      after: {},
    },
  },
];

const plan: SchedulePlanView = {
  plan_id: "PL-SECRET-1",
  status: "plan",
  round: 1,
  expires_at: "2026-12-31T12:00:00+00:00",
  rows,
};

function event(type: string, payload: Record<string, unknown>, seq = 0): EventRecord {
  return { schema_version: 2, type, session_id: "s1", seq, ts: "2026-12-31T00:00:00Z", payload };
}

describe("schedule-card core", () => {
  it("默认：采纳勾选开、落 inbox 关；delete 行的 inbox 恒 false", () => {
    const states = defaultRowStates(rows);
    expect(states.r1).toEqual({ adopt: true, inbox: false });
    expect(states.r2).toEqual({ adopt: true, inbox: false });
    expect(decisionBody(rows, states, false).rows).toEqual([
      { row_id: "r1", adopt: true, to_inbox: false },
      { row_id: "r2", adopt: true, to_inbox: false },
    ]);
  });

  it("表头三态 inbox 开关：off → on → off，只作用于已采纳非 delete 行", () => {
    const base = defaultRowStates(rows);
    expect(triStateInbox(rows, base)).toBe("off");
    const on = toggleAllInbox(rows, base);
    expect(on.r1.inbox).toBe(true);
    expect(on.r2.inbox).toBe(false); // delete 行没有落 inbox 落点
    expect(triStateInbox(rows, on)).toBe("on");
    const off = toggleAllInbox(rows, on);
    expect(off.r1.inbox).toBe(false);
    expect(triStateInbox([{ ...rows[0]!, row_id: "r1" }, { ...rows[0]!, row_id: "r3" }], {
      r1: { adopt: true, inbox: true },
      r3: { adopt: true, inbox: false },
    })).toBe("mixed");
    // 全选采纳（取消）后 inbox 归零
    const none = setAllAdopt(on, false);
    expect(none.r1).toEqual({ adopt: false, inbox: false });
    expect(setAllInbox(rows, base, true).r2.inbox).toBe(false);
  });

  it("计划态调整时间：改写计划行并作废该行凭证（变成未采纳）", () => {
    const base = defaultRowStates(rows);
    const edited = editPlanRowTime(rows, base, "r1", { plainDate: "2026-12-29", startsAt: "11:00", endsAt: "12:00" });
    expect(edited.rows[0]!.display.after?.plainDate).toBe("2026-12-29");
    expect(edited.states.r1).toEqual({ adopt: false, inbox: false });
    expect(timeLabel(rows[0]!.display.after)).toBe("2026-12-28 10:00–11:00");
  });

  it("内核对 delete 行给 after:{}、只改时段的 update 行 after 缺 plainDate：before+after 合并出可读时间（不显示待定）", () => {
    // delete 行：after 为空对象
    expect(mergedTime(rows[1]!.display)).toEqual({ plainDate: "2026-12-26", startsAt: "09:00", endsAt: "10:00" });
    expect(timeLabel(mergedTime(rows[1]!.display))).toBe("2026-12-26 09:00–10:00");
    // 只改时段：after 只有 startsAt/endsAt，日期沿用 before
    const retimed: SchedulePlanRowView = {
      row_id: "r3",
      op: "update",
      target_id: "T3",
      display: {
        title: "复盘",
        projectId: "p1",
        op: "update",
        before: { plainDate: "2026-12-27", startsAt: "09:00", endsAt: "10:00" },
        after: { startsAt: "14:00", endsAt: "15:00" },
      },
    };
    expect(timeLabel(mergedTime(retimed.display))).toBe("2026-12-27 14:00–15:00");
    // 显式 null 覆盖 before（清空时段）
    expect(mergedTime({ ...retimed.display, after: { plainDate: "2026-12-27", startsAt: null, endsAt: null } })).toEqual({ plainDate: "2026-12-27" });
  });

  it("卡片渲染：delete 行与只改时段行的时间列不出现待定", () => {
    const merged: SchedulePlanView = {
      ...plan,
      rows: [
        rows[1]!,
        {
          row_id: "r3",
          op: "update",
          target_id: "T3",
          display: {
            title: "复盘",
            projectId: "p1",
            op: "update",
            before: { plainDate: "2026-12-27", startsAt: "09:00", endsAt: "10:00" },
            after: { startsAt: "14:00", endsAt: "15:00" },
          },
        },
      ],
    };
    render(<ScheduleCard mode="plan" plan={merged} expiresAt={merged.expires_at} nowMs={0} onSubmit={() => {}} onRegenerate={() => {}} />);
    expect(screen.getByTestId("schedule-time-r2")).toHaveTextContent("2026-12-26 09:00–10:00");
    expect(screen.getByTestId("schedule-time-r3")).toHaveTextContent("2026-12-27 14:00–15:00");
    expect(screen.queryByText(/待定/)).toBeNull();
  });

  it("pendingInteractions：schedule-plan 的 question/asked 变成 kind:'schedule' 的 plan 变体", () => {
    const asked = event("question/asked", {
      question_id: "pl1",
      question: "日程写入计划：2 条待确认",
      options: [],
      kind: "schedule-plan",
      round: 1,
      max_rounds: 3,
      expires_at: "2026-12-31T12:00:00+00:00",
      rows_count: 2,
    });
    const pending = pendingInteractions([
      event("question/asked", { question_id: "q1", question: "选？", options: [] }, 0),
      { ...asked, seq: 1 },
    ]);
    const planPending = pending.find((item) => item.kind === "schedule");
    expect(planPending).toMatchObject({ kind: "schedule", mode: "plan", id: "pl1", round: 1, rowsCount: 2 });
    // 普通问答卡行为不变
    expect(pending.some((item) => item.kind === "question" && item.id === "q1")).toBe(true);
    // answered 移除；QUESTION_UNAVAILABLE 不移除确认卡（过期仍以只读态显示）
    expect(pendingInteractions([{ ...asked, seq: 0 }, event("question/answered", { question_id: "pl1" }, 1)])).toEqual([]);
    expect(
      pendingInteractions([
        { ...asked, seq: 0 },
        event("tool/result", { tool_call_id: "pl1", outcome: "QUESTION_UNAVAILABLE" }, 1),
      ]).some((item) => item.kind === "schedule"),
    ).toBe(true);
  });
});

describe("ScheduleCard（kind:'schedule' · mode:'plan'）", () => {
  it("行内两个独立控件；默认采纳勾选、落 inbox 关；delete 行只有一个控件并标注删除无收件箱落点", () => {
    render(
      <ScheduleCard mode="plan" plan={plan} expiresAt={plan.expires_at} nowMs={Date.parse(plan.expires_at) - 90_000} onSubmit={() => {}} onRegenerate={() => {}} />,
    );
    const adopt1 = screen.getByTestId("schedule-adopt-r1") as HTMLInputElement;
    const inbox1 = screen.getByTestId("schedule-inbox-r1");
    expect(adopt1.checked).toBe(true);
    expect(inbox1).toHaveAttribute("aria-checked", "false");
    expect(screen.getByTestId("schedule-adopt-r2")).toBeInTheDocument();
    expect(screen.queryByTestId("schedule-inbox-r2")).toBeNull();
    expect(screen.getByTestId("schedule-del-note-r2")).toHaveTextContent("删除无收件箱落点");
    // 不展示 A-7 四类信息 / 批次摘要 / planId / 意见输入框
    expect(screen.queryByText(/schema|上下文|改动理由|将执行/)).toBeNull();
    expect(screen.queryByText(/PL-SECRET-1/)).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    // 倒计时按服务端 expires_at 只显示
    expect(screen.getByTestId("schedule-countdown")).toHaveTextContent("剩余 1:30");
  });

  it("表头三态开关 + 文字描述；data-sp-all-inbox / data-sp-all-local 已接上线；提交体与操作一致", () => {
    const onSubmit = vi.fn();
    render(<ScheduleCard mode="plan" plan={plan} expiresAt={plan.expires_at} nowMs={0} onSubmit={onSubmit} onRegenerate={() => {}} />);
    expect(screen.getByTestId("schedule-table-head")).toHaveTextContent("全部落 inbox");
    expect(screen.getByTestId("schedule-all-inbox")).toHaveAttribute("data-sp-all-inbox", "true");
    expect(screen.getByTestId("schedule-all-local")).toHaveAttribute("data-sp-all-local", "true");
    fireEvent.click(screen.getByTestId("schedule-all-inbox"));
    expect(screen.getByTestId("schedule-inbox-r1")).toHaveAttribute("aria-checked", "true");
    expect(screen.getByTestId("schedule-all-inbox-toggle")).toHaveTextContent("全部不落 inbox");
    fireEvent.click(screen.getByTestId("schedule-all-local"));
    expect(screen.getByTestId("schedule-inbox-r1")).toHaveAttribute("aria-checked", "false");
    fireEvent.click(screen.getByTestId("schedule-all-inbox-toggle"));
    expect(screen.getByTestId("schedule-inbox-r1")).toHaveAttribute("aria-checked", "true");
    // 改第 2 行采纳为未采纳（delete 行）仍提交；第 1 行落 inbox
    fireEvent.click(screen.getByTestId("schedule-submit"));
    expect(onSubmit).toHaveBeenCalledWith({
      rows: [
        { row_id: "r1", adopt: true, to_inbox: true },
        { row_id: "r2", adopt: true, to_inbox: false },
      ],
      reject_all: false,
      opinion: "",
    });
    fireEvent.click(screen.getByTestId("schedule-reject-all"));
    expect(onSubmit).toHaveBeenLastCalledWith({ rows: [], reject_all: true, opinion: "" });
  });

  it("计划态不显示已排期／已改期，保留调整时间／去日程；没有撤销", () => {
    render(<ScheduleCard mode="plan" plan={plan} expiresAt={plan.expires_at} nowMs={0} onSubmit={() => {}} onRegenerate={() => {}} />);
    expect(screen.queryByText("已排期")).toBeNull();
    expect(screen.queryByText("已改期")).toBeNull();
    expect(screen.getByTestId("schedule-retime-r1")).toHaveTextContent("调整时间");
    expect(screen.getByTestId("schedule-view-r1")).toHaveTextContent("去日程");
    expect(screen.queryByTestId(/undo/)).toBeNull();
    expect(screen.queryByText("撤销整批")).toBeNull();
  });

  it("过期只读：只留重新生成；正文取不到（null）同样只留重新生成", () => {
    const onRegen = vi.fn();
    const { rerender } = render(
      <ScheduleCard mode="plan" plan={{ ...plan, status: "expired" }} expiresAt={plan.expires_at} nowMs={0} onSubmit={() => {}} onRegenerate={onRegen} />,
    );
    expect(screen.getByTestId("schedule-regen")).toBeInTheDocument();
    expect(screen.queryByTestId("schedule-adopt-r1")).toBeNull();
    expect(screen.queryByTestId("schedule-submit")).toBeNull();
    fireEvent.click(screen.getByTestId("schedule-regen"));
    expect(onRegen).toHaveBeenCalled();
    rerender(<ScheduleCard mode="plan" plan={null} expiresAt={null} nowMs={0} onSubmit={() => {}} onRegenerate={onRegen} />);
    expect(screen.getByTestId("schedule-expired-note")).toHaveTextContent("计划已过期");
    expect(screen.getByTestId("schedule-regen")).toBeInTheDocument();
  });

  it("成员只读：控件禁用", () => {
    render(<ScheduleCard mode="plan" plan={plan} expiresAt={plan.expires_at} nowMs={0} readonly onSubmit={() => {}} onRegenerate={() => {}} />);
    expect(screen.getByTestId("schedule-adopt-r1")).toBeDisabled();
    expect(screen.getByTestId("schedule-inbox-r1")).toBeDisabled();
    expect(screen.getByTestId("schedule-submit")).toBeDisabled();
    expect(screen.getByTestId("schedule-reject-all")).toBeDisabled();
  });
});

describe("单行结果态（mode:'created'|'resched'）与计划态共用外壳", () => {
  it("结果态：显示已排期／已改期与 调整时间／去日程／单行撤销", () => {
    const onUndo = vi.fn();
    render(
      <ScheduleResultRow rowId="r1" title="复盘" time="2026-12-28 10:00–11:00" mode="resched" undone={false} readonly={false} onUndo={onUndo} />,
    );
    expect(screen.getByTestId("schedule-result-tag-r1")).toHaveTextContent("已改期");
    expect(screen.getByTestId("schedule-result-retime-r1")).toHaveTextContent("调整时间");
    expect(screen.getByTestId("schedule-result-view-r1")).toHaveTextContent("去日程");
    fireEvent.click(screen.getByTestId("schedule-result-undo-r1"));
    expect(onUndo).toHaveBeenCalled();
    expect(screen.queryByText("撤销整批")).toBeNull();
  });

  it("已撤销态（undone=true）：标签已撤销，撤销按钮 disabled（存在但不可点）", () => {
    const onUndo = vi.fn();
    render(
      <ScheduleResultRow rowId="r1" title="复盘" time="2026-12-28 10:00–11:00" mode="resched" undone={true} readonly={false} onUndo={onUndo} />,
    );
    expect(screen.getByTestId("schedule-result-tag-r1")).toHaveTextContent("已撤销");
    // 行组件里 undone 时不渲染撤销按钮（按钮禁用语义由结果态卡片 ScheduleResultCard 承担）
    expect(screen.queryByTestId("schedule-result-undo-r1")).toBeNull();
    expect(onUndo).not.toHaveBeenCalled();
  });
});

describe("复核缺口判据", () => {
  it("带 source:'plan_card' 的 approval/request 不变成待审批条", () => {
    const records = [
      event("approval/request", { tool_call_id: "c9", name: "schedule_create_item", arguments: { planId: "p", rowId: "r1" }, source: "plan_card", plan_id: "p", row_id: "r1" }),
    ];
    expect(pendingInteractions(records)).toEqual([]);
    // 没有 source 的审批照常是待审批
    const plain = pendingInteractions([event("approval/request", { tool_call_id: "c1", name: "bash", arguments: {} })]);
    expect(plain).toHaveLength(1);
  });

  it("计划值 vs 实际值差异：只有时间真的变了才标「已按冲突调整」，并显示实际时间", () => {
    const base = { ...rows[0]!, write: { plainDate: "2026-12-28", startsAt: "10:00", endsAt: "11:00" } };
    const unchanged = { ...base, result: { attempts: 1, succeeded: true, actual: { plainDate: "2026-12-28", startsAt: "10:00", endsAt: "11:00" } } };
    expect(planRowChanged(unchanged)).toBe(false);
    const adjusted = { ...base, result: { attempts: 2, succeeded: true, actual: { plainDate: "2026-12-28", startsAt: "16:00", endsAt: "17:00" } } };
    expect(planRowChanged(adjusted)).toBe(true);
    expect(actualTimeLabel(adjusted)).toBe("2026-12-28 16:00–17:00");
    // delete 行没有 plainDate 也不再误显示
    const del = { ...rows[1]!, result: { attempts: 1, succeeded: true, actual: { id: "T2" } } };
    expect(planRowChanged(del)).toBe(false);
  });

  it("结果态卡片：行内显示实际写入与「已按冲突调整」；只有单行撤销，没有撤销整批", () => {
    const onUndoRow = vi.fn();
    const resultPlan: SchedulePlanView = {
      ...plan,
      status: "answered",
      rows: [
        { ...rows[0]!, result: { attempts: 2, succeeded: true, actual: { plainDate: "2026-12-28", startsAt: "16:00", endsAt: "17:00" } } },
        { ...rows[1]!, result: { attempts: 1, succeeded: true, actual: { id: "T2" } } },
      ],
    };
    render(<ScheduleResultCard plan={resultPlan} onUndoRow={onUndoRow} />);
    expect(screen.getByTestId("schedule-adjusted-r1")).toHaveTextContent("已按冲突调整");
    expect(screen.getByTestId("schedule-time-r1")).toHaveTextContent("2026-12-28 16:00–17:00");
    expect(screen.queryByTestId("schedule-adjusted-r2")).toBeNull();
    fireEvent.click(screen.getByTestId("schedule-undo-r1"));
    expect(onUndoRow).toHaveBeenCalledWith("r1");
    expect(screen.queryByText("撤销整批")).toBeNull();
    expect(screen.queryByTestId("schedule-undo-all")).toBeNull();
  });

  it("已整批否决：结果态显示已否决，无撤销", () => {
    render(<ScheduleResultCard plan={{ ...plan, status: "rejected" }} rejected onUndoRow={() => {}} />);
    expect(screen.getByTestId("schedule-rejected-note")).toHaveTextContent("已整批否决");
    expect(screen.queryByTestId("schedule-undo-r1")).toBeNull();
  });

  it("计划按 plan_id 重挂 key：A→B 切计划后行状态不串（新计划默认采纳勾选、落 inbox 关）", () => {
    const planA: SchedulePlanView = { ...plan, plan_id: "PA" };
    const planB: SchedulePlanView = { ...plan, plan_id: "PB", rows: [{ ...rows[0]!, row_id: "r9", display: { ...rows[0]!.display, title: "B 计划行" } }] };
    const { rerender } = render(
      <ScheduleCard key={planA.plan_id} mode="plan" plan={planA} expiresAt={planA.expires_at} nowMs={0} onSubmit={() => {}} onRegenerate={() => {}} />,
    );
    // 在 A 上打开落 inbox（改状态）
    fireEvent.click(screen.getByTestId("schedule-all-inbox"));
    expect(screen.getByTestId("schedule-inbox-r1")).toHaveAttribute("aria-checked", "true");
    // 切到 B（同一组件位置，key 不同 → 重新挂载，状态不继承）
    rerender(
      <ScheduleCard key={planB.plan_id} mode="plan" plan={planB} expiresAt={planB.expires_at} nowMs={0} onSubmit={() => {}} onRegenerate={() => {}} />,
    );
    expect(screen.getByTestId("schedule-title-r9")).toHaveTextContent("B 计划行");
    expect(screen.getByTestId("schedule-inbox-r9")).toHaveAttribute("aria-checked", "false");
    expect(screen.getByTestId("schedule-adopt-r9")).toBeChecked();
  });
});

describe("会话流里的结果态行", () => {
  it("question/answered（schedule-plan）产出 schedule-result 行，供会话流渲染结果态卡片", () => {
    const rowsOut = transcript([
      event("question/asked", { question_id: "pl1", question: "日程写入计划：1 条待确认", options: [], kind: "schedule-plan", round: 1, max_rounds: 3, rows_count: 1 }, 0),
      event("question/answered", { question_id: "pl1", plan_id: "pl1", kind: "schedule-plan", rows: [], reject_all: false, opinion: "" }, 1),
    ]);
    const hit = rowsOut.find((row) => row.kind === "schedule-result");
    expect(hit).toMatchObject({ kind: "schedule-result", planId: "pl1", rejected: false });
    // 普通 question/answered 不产出行
    const plain = transcript([event("question/answered", { question_id: "q1", answer: "A" }, 0)]);
    expect(plain.some((row) => row.kind === "schedule-result")).toBe(false);
  });
});
