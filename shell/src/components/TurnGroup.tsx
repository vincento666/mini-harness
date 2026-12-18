import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import {
  dominantCategory,
  stopLabelOf,
  titleOf,
  type Category,
  type TurnGroupRow,
} from "../core/groups";
import { waitHint, type PhaseView } from "../core/phases";
import { usePhaseClock } from "./usePhaseClock";
import Icon, { type IconName } from "./icons";

/** 轮标题的图标按事件语义取：工具跑什么就显示什么，没有语义就不画图标。 */
const CATEGORY_ICONS: Record<Category, IconName> = {
  read: "file",
  search: "search",
  write: "edit",
  edit: "edit",
  commands: "terminal",
  subagents: "model",
  plan: "check",
  questions: "more",
  tools: "gear",
};

function iconOf(view: TurnGroupRow, phase: PhaseView | null): IconName | null {
  if (view.blocked === true) return "shield";
  if (view.running) {
    if (phase?.phase === "approval") return "shield";
    if (phase?.phase === "question") return "more";
  }
  const category = dominantCategory(view.counts) ?? view.liveCategory;
  return category === null ? null : CATEGORY_ICONS[category];
}

/** 轮标题只说事件语义：工具聚合结果，或运行中的动作；结束态不再补状态词。 */
function titleOfView(view: TurnGroupRow, phase: PhaseView | null): string {
  if (view.blocked === true) return "被沙箱拦截";
  if (view.running && phase?.phase === "approval") return "等待你的审批";
  if (view.running && phase?.phase === "question") return "等待你的回答";
  return titleOf(view);
}

interface TurnGroupProps {
  view: TurnGroupRow;
  open: boolean;
  onToggle: () => void;
  nowMs: number;
  phase: PhaseView | null;
  /** 该轮是否有过程行（由画布先算好：折叠时子行不在 DOM，不能靠 children 判断）。 */
  hasProcess?: boolean;
  /** 折叠态下仍在跑的最新动作行：收起时只留这一行。 */
  preview?: ReactNode;
  /** 本轮平均输出速率；null = 还没有可算的定稿步。 */
  rate?: number | null;
  children?: ReactNode;
}

/**
 * 轮标题行：只有一个可点区域——标题文字本身；图标、箭头与行尾空白都不响应
 * 悬停与点击。行尾不放用时、速率或次数。折叠只作用于过程行，正文与消息由
 * 画布同级渲染，不进这里。
 */
export default function TurnGroup({
  view,
  open,
  onToggle,
  nowMs,
  phase,
  hasProcess,
  preview,
  rate = null,
  children,
}: TurnGroupProps) {
  const bodyId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const running = view.running;
  const mark = iconOf(view, phase);
  const title = titleOfView(view, phase);
  const toolCalls = Object.values(view.counts).reduce((sum, count) => sum + (count ?? 0), 0);
  // 异常收口只在展开态补一行，收起态仍不出现「已完成」这类状态词。
  const abnormalStop =
    view.stopReason !== null &&
    view.stopReason !== "MODEL_COMPLETED" &&
    view.stopReason !== "TOOL_CALLS"
      ? stopLabelOf(view.stopReason)
      : null;
  const phaseKey = phase === null ? null : `phase:${phase.phase}:${phase.seq ?? ""}`;
  const phaseMs = usePhaseClock(phaseKey, nowMs);
  const hint =
    running && phase?.phase === "awaiting" && phaseMs !== null ? waitHint(phaseMs) : null;
  // 没有工具、也没有运行/拦截语义的轮不画折叠行：正文直接摊在画布上。
  const show = hasProcess ?? (running || view.blocked === true || dominantCategory(view.counts) !== null);
  if (!show) return null;

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || !open) return;
    event.stopPropagation();
    onToggle();
    buttonRef.current?.focus();
  };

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
        className="turn-head"
      >
        {mark === null ? null : (
          <span
            data-testid="turn-group-icon"
            data-icon={mark}
            aria-hidden="true"
            className="turn-mark"
          >
            <Icon name={mark} size={16} />
          </span>
        )}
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
        </button>
        <span className="turn-chev" aria-hidden="true">
          <svg
            viewBox="0 0 16 16"
            width="12"
            height="12"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
            className={open ? "rotate-90" : ""}
          >
            <path d="m4 6 4 4 4-4" />
          </svg>
        </span>
      </div>
      {hint === null ? null : (
        <span data-testid="status-hint" className="sr-only text-fg-muted">
          {hint}
        </span>
      )}
      {!open && running && preview !== undefined ? (
        <div data-testid="turn-preview" className="turn-preview">
          {preview}
        </div>
      ) : null}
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
