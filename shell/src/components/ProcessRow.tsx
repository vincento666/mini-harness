import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";

interface ProcessRowProps {
  testId: string;
  data?: Record<string, string | number | boolean>;
  icon?: ReactNode;
  /** 字符图标运行中扫光；木棉图标自带 `.kapok-sweep`，不要再叠这一层遮罩。 */
  sweepIcon?: boolean;
  summary: ReactNode;
  meta?: ReactNode;
  actions?: ReactNode;
  /** 默认可收起；false = 统计条一类静态行，不暴露 disclosure。 */
  collapsible?: boolean;
  toggleLabel?: string;
  expanded?: boolean;
  onToggle?: () => void;
  children?: ReactNode;
}

/**
 * 画布里唯一的过程行结构：24px 摘要行（无圆角、无 hover 底色）+ 纯缩进展开体（无引导线）。
 * 透明覆盖按钮承载整行点击与键盘，动作按钮浮在它之上且不改变展开态。
 */
export default function ProcessRow({
  testId,
  data,
  icon,
  sweepIcon = false,
  summary,
  meta,
  actions,
  collapsible = true,
  toggleLabel,
  expanded,
  onToggle,
  children,
}: ProcessRowProps) {
  const open = expanded === true;
  const bodyId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const attrs: Record<string, string> = {};
  for (const [key, value] of Object.entries(data ?? {})) attrs[`data-${key}`] = String(value);
  if (collapsible) attrs["data-expanded"] = String(open);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || !open) return;
    // 嵌套在轮内：Esc 只收当前行，不冒泡到父轮 TurnGroup。
    event.stopPropagation();
    onToggle?.();
    buttonRef.current?.focus();
  };

  const summaryLayer = (
    <span
      data-testid={`${testId}-summary`}
      className="pointer-events-none flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 text-sm leading-6 text-fg-secondary group-hover/row:text-fg"
    >
      {icon === undefined ? null : (
        <span
          data-testid={`${testId}-icon`}
          aria-hidden="true"
          className={`size-4 shrink-0${sweepIcon ? " icon-sweep" : ""}`}
        >
          {icon}
        </span>
      )}
      {summary}
      {meta === undefined ? null : (
        <span className="flex min-w-0 shrink items-center gap-2 text-xs tabular-nums text-fg-muted">
          {meta}
        </span>
      )}
    </span>
  );

  if (!collapsible) {
    return (
      <div data-testid={testId} {...attrs}>
        <div data-testid={`${testId}-surface`} className="flex min-h-6 items-center px-2">
          {summaryLayer}
        </div>
      </div>
    );
  }

  return (
    <div data-testid={testId} {...attrs} onKeyDown={onKeyDown}>
      <div
        data-testid={`${testId}-surface`}
        className="group/row relative flex min-h-6 items-center px-2"
      >
        <button
          ref={buttonRef}
          type="button"
          aria-expanded={open}
          aria-controls={children === undefined ? undefined : bodyId}
          aria-label={toggleLabel}
          onClick={() => onToggle?.()}
          className="absolute inset-0"
        />
        {summaryLayer}
        {actions === undefined ? null : (
          <span
            className="relative z-local flex items-center gap-1"
            onClick={(event) => event.stopPropagation()}
          >
            {actions}
          </span>
        )}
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
      {open && children !== undefined ? (
        <div id={bodyId} role="region" className="ml-6 space-y-0.5 py-1 pl-1">
          {children}
        </div>
      ) : null}
    </div>
  );
}
