import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { stepMetaOf, type StepGroupRow } from "../core/groups";

interface StepGroupProps {
  view: StepGroupRow;
  open: boolean;
  onToggle: () => void;
  children?: ReactNode;
}

/**
 * 步骤标题行：内核的一步 = 一次模型请求 + 一批工具。标题只说「第几步」与该步的
 * 工具数、有无正文；动作行展开后才出现。默认折叠，正在执行的那一步默认展开。
 */
export default function StepGroup({ view, open, onToggle, children }: StepGroupProps) {
  const bodyId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || !open) return;
    event.stopPropagation();
    onToggle();
    buttonRef.current?.focus();
  };

  return (
    <div
      data-testid="step-block"
      data-step={view.step}
      data-state={view.running ? "running" : "done"}
      className={`sgroup${open ? " is-open" : ""}`}
      onKeyDown={onKeyDown}
    >
      <div
        data-testid="step-group"
        data-step={view.step}
        data-turn={view.turn}
        data-running={view.running}
        data-open={open}
        className="sgroup-head"
        onClick={(event) => {
          if ((event.target as Element).closest("button") !== null) return;
          onToggle();
        }}
      >
        <button
          ref={buttonRef}
          type="button"
          aria-expanded={open}
          aria-controls={bodyId}
          aria-label={open ? `收起第 ${view.step} 步` : `展开第 ${view.step} 步`}
          onClick={(event) => {
            event.stopPropagation();
            onToggle();
          }}
          data-testid="step-title"
          aria-live={view.running ? "polite" : undefined}
          className="sgroup-title"
        >
          步骤 {view.step}
        </button>
        <span data-testid="step-meta" aria-hidden="true" className="sgroup-meta">
          {stepMetaOf(view)}
        </span>
        <span className="sgroup-chev" aria-hidden="true">
          <svg
            viewBox="0 0 16 16"
            width="10"
            height="10"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
          >
            <path d="m4 6 4 4 4-4" />
          </svg>
        </span>
      </div>
      {open ? (
        <div id={bodyId} role="region" data-testid="step-body" className="sgroup-body">
          {children}
        </div>
      ) : null}
    </div>
  );
}
