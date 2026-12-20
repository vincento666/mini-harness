import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import {
  dominantCategory,
  stopLabelOf,
  titleOf,
  type TurnGroupRow,
} from "../core/groups";
import { formatDuration } from "../core/elapsed";
import { waitHint, type PhaseView } from "../core/phases";
import { usePhaseClock } from "./usePhaseClock";
import Chevron from "./Chevron";
import Icon from "./icons";

function durationOf(view: TurnGroupRow): string | null {
  if (view.startedAt === null || view.endedAt === null) return null;
  const started = Date.parse(view.startedAt);
  const ended = Date.parse(view.endedAt);
  if (!Number.isFinite(started) || !Number.isFinite(ended)) return null;
  return formatDuration(Math.max(0, ended - started));
}

/** 轮标题只说事件语义：运行中取相位，结束后统一「已完成，用时 …」。 */
function titleOfView(
  view: TurnGroupRow,
  phase: PhaseView | null,
  duration: string | null,
): string {
  if (view.blocked === true) return "被沙箱拦截";
  if (view.running) {
    if (phase?.phase === "approval") return "等待你的审批";
    if (phase?.phase === "question") return "等待你的回答";
    return titleOf(view);
  }
  if (view.stopReason === "ABORTED") return "已停止";
  const label = stopLabelOf(view.stopReason);
  return duration === null ? label : `${label}，用时 ${duration}`;
}


interface TurnGroupProps {
  view: TurnGroupRow;
  open: boolean;
  onToggle: () => void;
  nowMs: number;
  phase: PhaseView | null;
  /** 该轮是否有过程行（由画布先算好：折叠时子行不在 DOM，不能靠 children 判断）。 */
  hasProcess?: boolean;
  /** 本轮平均输出速率；null = 还没有可算的定稿步。 */
  rate?: number | null;
  children?: ReactNode;
}

/**
 * 轮标题行：唯一可点区域是包着标题文字与箭头的内层 button；图标与行尾空白
 * 不响应悬停与点击。行尾不放用时、速率或次数。折叠只作用于过程行，正文与
 * 消息由画布同级渲染，不进这里。
 */
export default function TurnGroup({
  view,
  open,
  onToggle,
  nowMs,
  phase,
  hasProcess,
  rate = null,
  children,
}: TurnGroupProps) {
  const bodyId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const running = view.running;
  const stopped = !running && view.stopReason === "ABORTED";
  const duration = durationOf(view);
  const title = titleOfView(view, phase, duration);
  const toolCalls = Object.values(view.counts).reduce((sum, count) => sum + (count ?? 0), 0);
  // 异常收口只在展开态补一行，收起态仍不出现「已完成」这类状态词。
  const abnormalStop =
    view.stopReason !== null &&
    view.stopReason !== "MODEL_COMPLETED" &&
    view.stopReason !== "TOOL_CALLS" &&
    view.stopReason !== "ABORTED"
      ? stopLabelOf(view.stopReason)
      : null;
  const phaseKey = phase === null ? null : `phase:${phase.phase}:${phase.seq ?? ""}`;
  const phaseMs = usePhaseClock(phaseKey, nowMs);
  const hint =
    running && phase?.phase === "awaiting" && phaseMs !== null ? waitHint(phaseMs) : null;
  // 有思考/工具/拦截语义的轮才画可点的折叠行；没有过程行的轮不折叠正文。
  const collapsible =
    !stopped &&
    (hasProcess ?? (running || view.blocked === true || dominantCategory(view.counts) !== null));
  // 运行中还没有过程行时不画标题（正文自己会长出来）；收尾后恒留标题，否则门户首条
  // 消息这类只回正文的轮结束后读不到「已完成，用时 …」，看不出这一轮已经结束。
  if (running && !collapsible) return null;

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || !open) return;
    event.stopPropagation();
    onToggle();
    buttonRef.current?.focus();
  };

  if (stopped) {
    return (
      <div
        data-testid="turn-block"
        data-turn={view.turn}
        data-state="stopped"
        className="turn turn-stopped"
      >
        <div
          data-testid="turn-group"
          data-turn={view.turn}
          data-running="false"
          data-open="false"
          data-static="true"
          className="turn-head is-terminal"
        >
          <span data-testid="turn-group-title" className="turn-title">
            已停止
          </span>
        </div>
      </div>
    );
  }

  // 无过程行的收尾轮：标题可读但不可折叠，不造空展开体与假箭头。
  if (!collapsible) {
    return (
      <div data-testid="turn-block" data-turn={view.turn} data-state="done" className="turn">
        <div
          data-testid="turn-group"
          data-turn={view.turn}
          data-running="false"
          data-open="false"
          data-static="true"
          className="turn-head is-terminal"
        >
          <span data-testid="turn-group-title" className="turn-title">
            {title}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div
      data-testid="turn-block"
      data-turn={view.turn}
      className={`turn${open ? " is-open" : ""}${running ? " sweep-host" : ""}`}
      data-state={running ? "running" : "done"}
      onKeyDown={onKeyDown}
    >
      <div
        data-testid="turn-group"
        data-turn={view.turn}
        data-running={running}
        data-open={open}
        className={`turn-head${running ? "" : " is-terminal"}`}
      >
        <button
          ref={buttonRef}
          type="button"
          data-testid="turn-title-button"
          aria-expanded={open}
          aria-controls={bodyId}
          aria-label={open ? "收起本轮过程" : "展开本轮过程"}
          onClick={onToggle}
          className="turn-title-button"
        >
          <span
            data-testid="turn-group-title"
            aria-live={running ? "polite" : undefined}
            className="turn-title"
          >
            {title}
          </span>
          <Chevron open={open} testId="turn-chevron" className="turn-chev" />
        </button>
      </div>
      {hint === null ? null : (
        <span data-testid="status-hint" className="sr-only text-fg-muted">
          {hint}
        </span>
      )}
      {open ? (
        <div id={bodyId} role="region" className="turn-body">
          <div data-testid="turn-stats" className="turn-stats">
            <span>{view.steps} 步</span>
            <span aria-hidden="true">·</span>
            <span>{toolCalls} 次工具调用</span>
            <span aria-hidden="true">·</span>
            <span>{view.files.length} 个文件</span>
            {rate === null ? null : (
              <>
                <span aria-hidden="true">·</span>
                <span data-testid="turn-rate">回合均值 {rate} token/s</span>
              </>
            )}
          </div>
          {abnormalStop === null ? null : (
            <p data-testid="turn-stop" className="turn-stop">
              {abnormalStop}
            </p>
          )}
          {view.blocked === true ? (
            <div data-testid="sandbox-restricted" className="restricted">
              <div className="restricted-badge" aria-hidden="true">
                <Icon name="shield" size={18} />
              </div>
              <strong>完全访问暂未开放</strong>
              <p>当前版本仅支持只读与工作区可写，工作区以外的写入会被沙箱拦下。</p>
              <div className="mode-list">
                <div className="mode-item">
                  <Icon name="check" size={14} />
                  <div>
                    <strong>只读</strong> · 查看文件，不修改内容。
                  </div>
                </div>
                <div className="mode-item">
                  <Icon name="check" size={14} />
                  <div>
                    <strong>工作区可写</strong> · 仅在当前工作目录创建与修改。
                  </div>
                </div>
                <div className="mode-item disabled">
                  <Icon name="close" size={14} />
                  <div>
                    <strong>完全访问 · 未开放</strong> · 权限菜单中该项禁用并给出原因。
                  </div>
                </div>
              </div>
            </div>
          ) : null}
          {children}
        </div>
      ) : null}
    </div>
  );
}
