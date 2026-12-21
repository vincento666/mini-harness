import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { formatElapsed } from "../core/elapsed";
import {
  dominantCategory,
  endLabelOf,
  metaOf,
  titleOf,
  type Category,
  type TurnGroupRow,
} from "../core/groups";
import { waitHint, type PhaseView } from "../core/phases";
import { usePhaseClock } from "./usePhaseClock";
import Icon, { type IconName } from "./icons";
import KapokIcon from "./KapokIcon";

/** 轮标题的图标按状态取：工具跑什么就显示什么，其余状态用系统主题的木棉。 */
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

function iconOf(view: TurnGroupRow, phase: PhaseView | null): { name: IconName; brand: boolean } {
  if (view.blocked === true) return { name: "shield", brand: false };
  if (view.running) {
    if (phase?.phase === "approval") return { name: "shield", brand: false };
    if (phase?.phase === "question") return { name: "more", brand: false };
    // 执行相位：系统主题图标（木棉）亮主题副色，对应「执行中」这一行状态。
    return { name: "brain", brand: true };
  }
  // 其余状态用对应动作的图标；没有工具的分析轮仍回到系统主题图标。
  const category = dominantCategory(view.counts);
  return category === null
    ? { name: "brain", brand: true }
    : { name: CATEGORY_ICONS[category], brand: false };
}

/**
 * 轮次标题只承载「相位」：执行中 / 等待审批 / 等待回答；具体动作（正在运行命令、
 * 正在思考）只出现在展开后的动作行，避免两处重复、抢同一层注意力。
 */
function phaseLabel(view: TurnGroupRow, phase: PhaseView | null): string {
  if (view.blocked === true) return "被沙箱拦截";
  if (phase?.phase === "approval") return "等待你的审批";
  if (phase?.phase === "question") return "等待你的回答";
  return "执行中";
}

interface TurnGroupProps {
  view: TurnGroupRow;
  open: boolean;
  onToggle: () => void;
  nowMs: number;
  phase: PhaseView | null;
  /** 折叠态下仍在跑的最新动作行：step 收起时只留这一行。 */
  preview?: ReactNode;
  /** 运行中不渲染轮标题：总标题已经写了当前动作与秒数，避免两行重复。 */
  hideRunningHead?: boolean;
  children?: ReactNode;
}

/**
 * 轮次标题行：最新一轮（运行中）左侧木棉图标 + 扫光；历史轮用同宽占位，
 * 只有标题文字是按钮，整行点击也能开合；步骤体在标题行下方，展开后由 CSS 竖线串联。
 */
export default function TurnGroup({
  view,
  open,
  onToggle,
  nowMs,
  phase,
  preview,
  hideRunningHead = false,
  children,
}: TurnGroupProps) {
  const bodyId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const running = view.running;
  const turnMs = usePhaseClock(`turn:${view.turn}`, nowMs);
  const phaseKey = phase === null ? null : `phase:${phase.phase}:${phase.seq ?? ""}`;
  const phaseMs = usePhaseClock(phaseKey, nowMs);
  const title = running ? phaseLabel(view, phase) : titleOf(view);
  const meta = running ? `· ${formatElapsed(turnMs ?? 0)}···` : metaOf(view);
  const hint =
    running && phase?.phase === "awaiting" && phaseMs !== null ? waitHint(phaseMs) : null;
  const showHead = !(running && hideRunningHead);
  const mark = iconOf(view, phase);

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
      {showHead ? (
        <div
          data-testid="turn-group"
          data-turn={view.turn}
          data-running={running}
          data-open={open}
          className="turn-head min-h-6"
          onClick={(event) => {
            if ((event.target as Element).closest("button") !== null) return;
            onToggle();
          }}
        >
          <span className="turn-label">
            <span
              data-testid="turn-group-icon"
              data-icon={mark.name}
              aria-hidden="true"
              className={`turn-mark${mark.brand ? " brand" : ""}`}
            >
              {mark.brand ? <KapokIcon running={false} /> : <Icon name={mark.name} size={16} />}
            </span>
            <button
              ref={buttonRef}
              type="button"
              aria-expanded={open}
              aria-controls={bodyId}
              aria-label={open ? "收起本轮过程" : "展开本轮过程"}
              onClick={(event) => {
                event.stopPropagation();
                onToggle();
              }}
              data-testid="turn-group-title"
              aria-live={running ? "polite" : undefined}
              className="turn-title"
            >
              {title}
            </button>
          </span>
          {running ? (
            <span
              data-testid="turn-elapsed"
              aria-hidden="true"
              className="shrink-0 text-11 tabular-nums text-fg-muted"
            >
              {formatElapsed(turnMs ?? 0)}
            </span>
          ) : null}
          {running && phase !== null ? <span className="sr-only">{phase.text}</span> : null}
          {/* 运行中的相位已经写在标题里，右侧不再重复；收尾轮次才补收口状态。 */}
          {running ? null : (
            <span
              data-testid="turn-phase"
              data-stop={view.stopReason ?? ""}
              className={`turn-phase ${view.blocked === true ? "failed" : "done"}`}
              aria-hidden="true"
            >
              {endLabelOf(view)}
            </span>
          )}
          <span
            data-testid="turn-group-meta"
            aria-hidden="true"
            className="sr-only tabular-nums"
          >
            {meta}
          </span>
          {hint === null ? null : (
            <span data-testid="status-hint" className="sr-only text-fg-muted">
              {hint}
            </span>
          )}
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
      ) : null}
      {/* 标题行收起时等待提示仍要留给读屏：只在视觉上省掉重复的那一行。 */}
      {running && hideRunningHead && hint !== null ? (
        <span data-testid="status-hint" className="sr-only text-fg-muted">
          {hint}
        </span>
      ) : null}
      {!open && running && preview !== undefined ? (
        <div data-testid="turn-preview" className="turn-preview">
          {preview}
        </div>
      ) : null}
      {open ? (
        <div id={bodyId} role="region" className="turn-body space-y-0.5 pl-1">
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
