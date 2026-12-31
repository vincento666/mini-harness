import { useEffect, useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import { useAppStore } from "../stores/app";
import { useScheduleStore } from "../stores/schedule";
import {
  actualTimeLabel,
  defaultRowStates,
  decisionBody,
  planRowChanged,
  editPlanRowTime,
  formatCountdown,
  mergedTime,
  remainingMs,
  setAllAdopt,
  setAllInbox,
  timeLabel,
  toggleAllInbox,
  triStateInbox,
  type PlanRowState,
  type SchedulePlanView,
  type SchedulePlanRowView,
} from "../core/schedule-card";

/**
 * 日程卡（`kind:'schedule'` 一种类型）：`mode:'plan'` 是多行待确认的确认卡；`mode:'created'|'resched'`
 * 是既有单行结果态。两者**共用卡片外壳与行渲染**（这里的外壳 `CardShell` 与 `RowFrame`），
 * 不新增卡片类型、不把多行硬塞进单行渲染函数。
 *
 * 按 ADR-0083 §7 与 2026-12-31 裁决：卡片不展示 A-7 四类信息、卡片头无批次摘要、不渲染
 * `plan_id`、无计划级改动理由、无意见输入框、无长按拖动；撤销只做单行（没有「撤销整批」）。
 * 计划态不显示「已排期／已改期」，执行后行内才出现 调整时间／去日程／撤销。
 */

export interface ScheduleCardProps {
  mode: "plan";
  plan: SchedulePlanView | null;
  expiresAt: string | null;
  nowMs: number;
  /** 成员会话只读（不持有凭证）。 */
  readonly?: boolean;
  busy?: boolean;
  onSubmit: (body: ReturnType<typeof decisionBody>) => void;
  onRegenerate: () => void;
  /** 计划态「调整时间」的回写（改计划行、凭证作废）；缺省只做本地计划行改写。 */
  onAdjustPlanRow?: (rowId: string, time: { plainDate: string; startsAt: string; endsAt: string }) => void;
  /** 计划态「去日程」与结果态「撤销」由壳的日程面板承接。 */
  onOpenItem?: (itemId: string) => void;
}

const OP_LABEL: Record<string, string> = { create: "新建", update: "改期", delete: "删除" };

function CardShell({ children, title = "日程写入计划" }: { children: React.ReactNode; title?: string }) {
  return (
    <div data-testid="schedule-card" className="approval" data-kind="schedule">
      <div className="approval-main">
        <span className="approval-title">{title}</span>
      </div>
      {children}
    </div>
  );
}

function RowFrame({
  rowId,
  children,
  className,
}: {
  rowId: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div data-testid={`schedule-row-${rowId}`} className={`schedule-row ${className ?? ""}`.trim()}>
      {children}
    </div>
  );
}

function PlanRow({
  row,
  state,
  readonly,
  onAdopt,
  onInbox,
  onRetime,
}: {
  row: SchedulePlanRowView;
  state: PlanRowState;
  readonly: boolean;
  onAdopt: (next: boolean) => void;
  onInbox: (next: boolean) => void;
  onRetime: (time: { plainDate: string; startsAt: string; endsAt: string }) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({
    plainDate: row.display.after?.plainDate ?? "",
    startsAt: row.display.after?.startsAt ?? "",
    endsAt: row.display.after?.endsAt ?? "",
  });
  const time = mergedTime(row.display);
  return (
    <RowFrame rowId={row.row_id}>
      {/* 两个独立控件：采纳（勾选，默认勾选）+ 落 inbox（开关，默认关） */}
      <input
        type="checkbox"
        data-testid={`schedule-adopt-${row.row_id}`}
        checked={state.adopt}
        disabled={readonly}
        aria-label="采纳这一条"
        onChange={(event) => onAdopt(event.target.checked)}
      />
      {row.op === "delete" ? (
        <span data-testid={`schedule-del-note-${row.row_id}`} className="text-11 text-fg-muted">
          删除无收件箱落点
        </span>
      ) : (
        <button
          type="button"
          role="switch"
          data-testid={`schedule-inbox-${row.row_id}`}
          aria-checked={state.adopt && state.inbox}
          aria-label="落到收件箱"
          disabled={readonly || !state.adopt}
          onClick={() => onInbox(!state.inbox)}
        >
          {state.adopt && state.inbox ? "落 inbox" : "不落 inbox"}
        </button>
      )}
      <span data-testid={`schedule-title-${row.row_id}`}>{row.display.title}</span>
      <span data-testid={`schedule-op-${row.row_id}`}>{OP_LABEL[row.op] ?? row.op}</span>
      <span data-testid={`schedule-time-${row.row_id}`}>{timeLabel(time)}</span>
      <span data-testid={`schedule-project-${row.row_id}`}>{row.display.projectId}</span>
      {row.result?.succeeded === true ? (
        <span data-testid={`schedule-result-actual-${row.row_id}`} className="text-11 text-fg-muted">
          {planRowChanged(row) ? "已写入（已按冲突调整）" : "已写入"} {actualTimeLabel(row)}
        </span>
      ) : null}
      {row.op === "delete" ? null : (
        <button
          type="button"
          data-testid={`schedule-retime-${row.row_id}`}
          disabled={readonly}
          onClick={() => (editing ? onRetime(draft) : setEditing(true))}
        >
          {editing ? "保存时间" : "调整时间"}
        </button>
      )}
      <button type="button" data-testid={`schedule-view-${row.row_id}`} disabled={readonly}>
        去日程
      </button>
      {editing ? (
        <span data-testid={`schedule-edit-${row.row_id}`}>
          <input
            aria-label="日期"
            value={draft.plainDate}
            onChange={(event) => setDraft({ ...draft, plainDate: event.target.value })}
          />
          <input
            aria-label="开始"
            value={draft.startsAt}
            onChange={(event) => setDraft({ ...draft, startsAt: event.target.value })}
          />
          <input
            aria-label="结束"
            value={draft.endsAt}
            onChange={(event) => setDraft({ ...draft, endsAt: event.target.value })}
          />
        </span>
      ) : null}
    </RowFrame>
  );
}

export default function ScheduleCard({
  plan,
  expiresAt,
  nowMs,
  readonly = false,
  busy = false,
  onSubmit,
  onRegenerate,
  onAdjustPlanRow,
}: ScheduleCardProps) {
  const rows = useMemo(() => plan?.rows ?? [], [plan]);
  const [rowStates, setRowStates] = useState<Record<string, PlanRowState>>(() => defaultRowStates(rows));
  const [localRows, setLocalRows] = useState<SchedulePlanRowView[] | null>(null);
  const shownRows = localRows ?? rows;
  const states = localRows === null ? { ...defaultRowStates(rows), ...rowStates } : rowStates;
  if (plan === null) {
    // 取不到正文（进程结束 / 已过期）：过期只读态，只留「重新生成」。
    return (
      <CardShell>
        <p data-testid="schedule-expired-note" className="approval-desc">
          计划已过期，未执行任何改动；可引用这条消息回复修改意见，或直接重新生成新计划。
        </p>
        <div className="approval-actions">
          <button type="button" data-testid="schedule-regen" disabled={readonly} onClick={() => onRegenerate()}>
            重新生成
          </button>
        </div>
      </CardShell>
    );
  }
  const expired = plan.status === "expired";
  const remaining = remainingMs(expiresAt, nowMs);
  const tri = triStateInbox(shownRows, states);
  const triLabel =
    tri === "on" ? "全部不落 inbox" : tri === "mixed" ? "全部落 inbox" : "全部落 inbox";
  const adoptedCount = shownRows.filter((row) => states[row.row_id]?.adopt === true).length;

  function setRow(rowId: string, next: PlanRowState) {
    setRowStates({ ...states, [rowId]: next });
  }

  if (expired) {
    return (
      <CardShell>
        <span data-testid="schedule-badge" data-state="expired">
          计划已过期
        </span>
        <p data-testid="schedule-expired-note" className="approval-desc">
          计划已过期，未执行任何改动；可引用这条消息回复修改意见，或直接重新生成新计划。
        </p>
        <div className="approval-actions">
          <button type="button" data-testid="schedule-regen" disabled={readonly} onClick={() => onRegenerate()}>
            重新生成
          </button>
        </div>
      </CardShell>
    );
  }

  return (
    <CardShell>
      <span data-testid="schedule-badge" data-state={plan.status}>
        待确认
      </span>
      <span data-testid="schedule-countdown" className="text-11 text-fg-muted">
        {`剩余 ${formatCountdown(remaining)}`}
      </span>
      {/* 表头：全选采纳 + 单个三态 inbox 开关 + 文字描述（不是两个独立按钮） */}
      <div data-testid="schedule-table-head">
        <input
          type="checkbox"
          data-testid="schedule-all-adopt"
          data-sp-all-adopt="true"
          checked={adoptedCount > 0 && adoptedCount === shownRows.length}
          disabled={readonly}
          aria-label="全选采纳"
          onChange={(event) => setRowStates(setAllAdopt(states, event.target.checked))}
        />
        <button
          type="button"
          role="switch"
          data-sp-all-inbox-toggle="true"
          data-testid="schedule-all-inbox-toggle"
          aria-checked={tri === "mixed" ? "mixed" : tri === "on" ? "true" : "false"}
          disabled={readonly || rows.length === 0}
          onClick={() => setRowStates(toggleAllInbox(shownRows, states))}
        >
          {triLabel}
        </button>
        {/* 原型里的两个死 handler 接上线：全部落 inbox / 全部不落 */}
        <button
          type="button"
          data-sp-all-inbox="true"
          data-testid="schedule-all-inbox"
          disabled={readonly}
          onClick={() => setRowStates(setAllInbox(shownRows, states, true))}
        >
          全部落 inbox
        </button>
        <button
          type="button"
          data-sp-all-local="true"
          data-testid="schedule-all-local"
          disabled={readonly}
          onClick={() => setRowStates(setAllInbox(shownRows, states, false))}
        >
          全部不落
        </button>
      </div>
      {shownRows.map((row) => (
        <PlanRow
          key={row.row_id}
          row={row}
          state={states[row.row_id] ?? { adopt: true, inbox: false }}
          readonly={readonly}
          onAdopt={(next) => setRow(row.row_id, { adopt: next, inbox: next ? states[row.row_id]?.inbox ?? false : false })}
          onInbox={(next) => setRow(row.row_id, { adopt: true, inbox: next })}
          onRetime={(time) => {
            const edited = editPlanRowTime(shownRows, states, row.row_id, time);
            setLocalRows(edited.rows);
            setRowStates(edited.states);
            onAdjustPlanRow?.(row.row_id, time);
          }}
        />
      ))}
      <div className="approval-actions">
        <button
          type="button"
          data-testid="schedule-reject-all"
          disabled={readonly || busy}
          onClick={() => onSubmit(decisionBody(shownRows, states, true))}
        >
          整批否决
        </button>
        <button
          type="button"
          data-testid="schedule-regen"
          disabled={readonly || busy}
          onClick={() => onRegenerate()}
        >
          重新生成
        </button>
        <button
          type="button"
          data-testid="schedule-submit"
          disabled={readonly || busy || adoptedCount === 0}
          onClick={() => onSubmit(decisionBody(shownRows, states, false))}
        >
          {`执行 ${adoptedCount} 条`}
        </button>
      </div>
      {/* 卡片头不显示批次摘要、不渲染 plan_id、不展示计划级理由、没有意见输入框 */}
    </CardShell>
  );
}

/** 单行结果态（`mode:'created' | 'resched'`）：与计划卡共用外壳与行渲染；执行后只有**单行**撤销。 */
export function ScheduleResultRow({
  rowId,
  title,
  time,
  mode,
  undone,
  readonly,
  onUndo,
}: {
  rowId: string;
  title: string;
  time: string;
  mode: "created" | "resched";
  undone: boolean;
  readonly: boolean;
  onUndo: () => void;
}) {
  return (
    <CardShell>
      <RowFrame rowId={rowId} className="is-res">
        <span data-testid={`schedule-result-tag-${rowId}`}>
          {undone ? "已撤销" : mode === "resched" ? "已改期" : "已排期"}
        </span>
        <span data-testid={`schedule-result-title-${rowId}`}>{title}</span>
        <span data-testid={`schedule-result-time-${rowId}`}>{time}</span>
        <button type="button" data-testid={`schedule-result-retime-${rowId}`} disabled={readonly}>
          调整时间
        </button>
        <button type="button" data-testid={`schedule-result-view-${rowId}`} disabled={readonly}>
          去日程
        </button>
        {!undone ? (
          <button
            type="button"
            data-testid={`schedule-result-undo-${rowId}`}
            disabled={readonly}
            onClick={() => onUndo()}
          >
            撤销
          </button>
        ) : null}
      </RowFrame>
    </CardShell>
  );
}

/** 结果态卡片：执行后（或已整批否决）同一张 `kind:'schedule'` 卡片转为结果态，行内显示
 *  实际写入参数与「已按冲突调整」，并提供 调整时间/去日程/**单行**撤销（没有整批撤销）。 */
export function ScheduleResultCard({
  plan,
  rejected = false,
  readonly = false,
  busy = false,
  onAdjustTime,
  onUndoRow,
  onRegenerate,
  onOpenItem,
}: {
  plan: SchedulePlanView | null;
  rejected?: boolean;
  readonly?: boolean;
  busy?: boolean;
  onAdjustTime?: (rowId: string, time: { plainDate: string; startsAt: string; endsAt: string }) => void;
  onUndoRow?: (rowId: string) => void;
  onRegenerate?: () => void;
  onOpenItem?: (itemId: string) => void;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState({ plainDate: "", startsAt: "", endsAt: "" });
  if (plan === null) {
    return (
      <CardShell>
        <p data-testid="schedule-result-note" className="approval-desc">
          计划正文已不可用（进程结束或已过期）。
        </p>
      </CardShell>
    );
  }
  const isRejected = rejected || plan.status === "rejected";
  return (
    <CardShell>
      <span data-testid="schedule-badge" data-state={isRejected ? "rejected" : plan.status}>
        {isRejected ? "已否决" : "已执行"}
      </span>
      {isRejected ? (
        <p data-testid="schedule-rejected-note" className="approval-desc">
          已整批否决，未执行任何改动；可引用这条消息回复修改意见，或直接重新生成新计划。
        </p>
      ) : null}
      {plan.rows.map((row) => {
        const res = row.result ?? null;
        const written = res?.succeeded === true;
        const undone = res?.undone === true;
        const itemId = row.target_id ?? (typeof res?.actual?.item_id === "string" ? res.actual.item_id : null);
        return (
          <RowFrame key={row.row_id} rowId={row.row_id} className="is-res">
            <span
              data-testid={`schedule-result-tag-${row.row_id}`}
              data-status={undone ? "undone" : written ? "written" : "skipped"}
            >
              {undone ? "已撤销" : written ? "已写入" : "未执行"}
            </span>
            <span data-testid={`schedule-title-${row.row_id}`}>{row.display.title}</span>
            <span data-testid={`schedule-time-${row.row_id}`}>
              {written ? actualTimeLabel(row) : timeLabel(mergedTime(row.display))}
            </span>
            {written && planRowChanged(row) ? (
              <span data-testid={`schedule-adjusted-${row.row_id}`}>已按冲突调整</span>
            ) : null}
            <button
              type="button"
              data-testid={`schedule-retime-${row.row_id}`}
              disabled={readonly || busy || !written || row.op === "delete"}
              onClick={() => {
                if (editing === row.row_id) {
                  onAdjustTime?.(row.row_id, draft);
                  setEditing(null);
                } else {
                  const actual = row.result?.actual ?? {};
                  setDraft({
                    plainDate: typeof actual.plainDate === "string" ? actual.plainDate : "",
                    startsAt: typeof actual.startsAt === "string" ? actual.startsAt : "",
                    endsAt: typeof actual.endsAt === "string" ? actual.endsAt : "",
                  });
                  setEditing(row.row_id);
                }
              }}
            >
              {editing === row.row_id ? "保存时间" : "调整时间"}
            </button>
            <button
              type="button"
              data-testid={`schedule-view-${row.row_id}`}
              disabled={readonly || itemId === null}
              onClick={() => (itemId === null ? undefined : onOpenItem?.(itemId))}
            >
              去日程
            </button>
            {written ? (
              <button
                type="button"
                data-testid={`schedule-undo-${row.row_id}`}
                disabled={readonly || busy || undone}
                title={undone ? "已撤销" : "撤销这一行"}
                onClick={() => onUndoRow?.(row.row_id)}
              >
                {undone ? "已撤销" : "撤销"}
              </button>
            ) : null}
            {editing === row.row_id ? (
              <span data-testid={`schedule-edit-${row.row_id}`}>
                <input aria-label="日期" value={draft.plainDate} onChange={(event) => setDraft({ ...draft, plainDate: event.target.value })} />
                <input aria-label="开始" value={draft.startsAt} onChange={(event) => setDraft({ ...draft, startsAt: event.target.value })} />
                <input aria-label="结束" value={draft.endsAt} onChange={(event) => setDraft({ ...draft, endsAt: event.target.value })} />
              </span>
            ) : null}
          </RowFrame>
        );
      })}
      {isRejected ? null : (
        <div className="approval-actions">
          <button type="button" data-testid="schedule-regen" disabled={readonly || busy} onClick={() => onRegenerate?.()}>
            重新生成
          </button>
        </div>
      )}
    </CardShell>
  );
}

/** 结果态卡片的会话流入口：按 `plan_id` 从宿主内存重取正文（结果回卡可见），绑定单行撤销。 */
export function ScheduleResultView({
  planId,
  rejected,
}: {
  planId: string;
  rejected: boolean;
}) {
  const plan = useAppStore((state) => state.schedulePlans[planId] ?? null);
  const refreshSchedulePlan = useAppStore((state) => state.refreshSchedulePlan);
  const adjustSchedulePlanRow = useAppStore((state) => state.adjustSchedulePlanRow);
  const undoSchedulePlanRow = useAppStore((state) => state.undoSchedulePlanRow);
  const recordCount = useAppStore((state) => state.projection.records.length);
  const [busy, setBusy] = useState(false);
  // 工具结果落盘后随记录数重取一次（结果回卡可见：实际写入参数）。
  useEffect(() => {
    void refreshSchedulePlan(planId);
  }, [planId, recordCount, refreshSchedulePlan]);
  useEffect(() => {
    void refreshSchedulePlan(planId);
  }, [planId, refreshSchedulePlan]);
  return (
    <ScheduleResultCard
      plan={plan}
      rejected={rejected}
      busy={busy}
      onUndoRow={(rowId) => {
        setBusy(true);
        void undoSchedulePlanRow(planId, rowId).finally(() => setBusy(false));
      }}
      onAdjustTime={(rowId, time) => {
        const row = plan?.rows.find((item) => item.row_id === rowId);
        const itemId =
          row?.target_id ??
          (typeof row?.result?.actual?.item_id === "string" ? row.result.actual.item_id : null);
        if (itemId === null || itemId === undefined) {
          void adjustSchedulePlanRow(planId, rowId, time);
          return;
        }
        void useScheduleStore.getState().writeItem(itemId, {
          plainDate: time.plainDate === "" ? null : time.plainDate,
          startsAt: time.startsAt === "" ? null : time.startsAt,
          endsAt: time.endsAt === "" ? null : time.endsAt,
        });
      }}
      onRegenerate={() => void useAppStore.getState().sendMessage("重新生成日程写入计划")}
      onOpenItem={(itemId) => useAppStore.getState().openScheduleItem(itemId)}
    />
  );
}

/** 把一条 `EventRecord` 的 `question/asked`（`kind: "schedule-plan"`）交给调用方；壳侧不读日志正文。 */
export function planQuestionOf(record: EventRecord): { planId: string } | null {
  if (record.type !== "question/asked" || record.payload.kind !== "schedule-plan") return null;
  const id = record.payload.question_id;
  return typeof id === "string" ? { planId: id } : null;
}

