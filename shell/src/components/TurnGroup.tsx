import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { formatElapsed } from "../core/elapsed";
import { metaOf, titleOf, type TurnGroupRow } from "../core/groups";
import { waitHint, type PhaseView } from "../core/phases";
import { usePhaseClock } from "./usePhaseClock";
import KapokIcon from "./KapokIcon";

interface TurnGroupProps {
  view: TurnGroupRow;
  open: boolean;
  onToggle: () => void;
  nowMs: number;
  phase: PhaseView | null;
  children?: ReactNode;
}

/**
 * 轮尾父行：该轮最后一条，运行中即状态行（相位词 + 时长），结束后是聚合标题。
 * 复用 `ProcessRow` 的几何，但 disclosure 自己实现——运行中也必须能展开。
 */
export default function TurnGroup({
  view,
  open,
  onToggle,
  nowMs,
  phase,
  children,
}: TurnGroupProps) {
  const bodyId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const running = view.running;
  const turnMs = usePhaseClock(`turn:${view.turn}`, nowMs);
  const phaseKey = phase === null ? null : `phase:${phase.phase}:${phase.seq ?? ""}`;
  const phaseMs = usePhaseClock(phaseKey, nowMs);
  const title = running && phase !== null ? phase.text : titleOf(view);
  const meta = running ? `· ${formatElapsed(turnMs ?? 0)}···` : metaOf(view);
  const hint =
    running && phase?.phase === "awaiting" && phaseMs !== null ? waitHint(phaseMs) : null;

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
      className={running ? "sweep-host" : undefined}
      onKeyDown={onKeyDown}
    >
      {open ? (
        <div id={bodyId} role="region" className="ml-6 space-y-0.5 py-1 pl-1">
          {children}
        </div>
      ) : null}
      <div data-testid="turn-group" data-turn={view.turn} data-running={running} data-open={open}>
        <div
          data-testid="turn-group-surface"
          className="group/row relative flex min-h-6 items-center px-2"
        >
          <button
            ref={buttonRef}
            type="button"
            aria-expanded={open}
            aria-controls={bodyId}
            aria-label={open ? "收起本轮过程" : "展开本轮过程"}
            onClick={onToggle}
            className="absolute inset-0"
          />
          <span
            data-testid="turn-group-icon"
            aria-hidden="true"
            className="pointer-events-none size-4 shrink-0"
          >
            <KapokIcon running={running} />
          </span>
          <span
            data-testid="turn-group-summary"
            className="pointer-events-none flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 pl-2 text-sm leading-6"
          >
            <span
              data-testid="turn-group-title"
              aria-live="polite"
              className={`text-fg-muted group-hover/row:text-fg-secondary ${
                running ? "status-shimmer" : ""
              }`}
            >
              {title}
            </span>
            <span
              data-testid="turn-group-meta"
              aria-hidden="true"
              className="text-xs tabular-nums text-fg-muted"
            >
              {meta}
            </span>
            {hint === null ? null : (
              <span data-testid="status-hint" className="text-xs text-fg-muted">
                {hint}
              </span>
            )}
          </span>
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className={`pointer-events-none size-3 shrink-0 text-fg-muted transition-transform duration-fast motion-reduce:transition-none ${
              open ? "rotate-90" : ""
            }`}
          >
            <path d="M6 3l5 5-5 5" />
          </svg>
        </div>
      </div>
    </div>
  );
}
