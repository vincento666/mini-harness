import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import Chevron from "./Chevron";

interface ProcessRowProps {
  testId: string;
  data?: Record<string, string | number | boolean>;
  icon?: ReactNode;
  /** 字符图标运行中扫光；木棉图标自带 `.kapok-sweep`，不要再叠这一层遮罩。 */
  sweepIcon?: boolean;
  /** 图标槽的类型，决定底色与颜色（reasoning / tool）。 */
  iconKind?: "reasoning" | "tool";
  /** 运行中整行扫光（原型 step.is-live）。 */
  live?: boolean;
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
 * 画布里的过程行：24px 标题行 + 24px 缩进（16px 图标槽 + 8px 间距），
 * 展开体在标题文字左侧再缩进 12px；步骤之间的竖线由 `.step::before` 画，不套卡片。
 */
export default function ProcessRow({
  testId,
  data,
  icon,
  sweepIcon = false,
  iconKind = "tool",
  live = false,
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

  // 箭头是标题簇的一员：紧跟标题、间距固定，长标题截断也不会把它推到行尾。
  // 计数（stat / 计时）只在展开后出现在同一行；折叠态只留标题。
  const summaryLayer = (
    <span
      data-testid={`${testId}-summary`}
      className="pointer-events-none flex min-w-0 flex-1 items-center gap-x-2 overflow-hidden"
    >
      <span className="step-title-group">
        <span className="step-title min-w-0 truncate">{summary}</span>
        {collapsible ? <Chevron open={open} testId={`${testId}-chevron`} /> : null}
      </span>
      {meta === undefined || !open ? null : (
        <span className={`step-meta${sweepIcon ? " icon-sweep" : ""}`}>{meta}</span>
      )}
    </span>
  );

  return (
    <div
      data-testid={testId}
      {...attrs}
      className={`step${collapsible ? "" : " is-standalone"}${live ? " is-live" : ""}`}
      onKeyDown={onKeyDown}
    >
      {icon === undefined ? null : (
        <span
          data-testid={`${testId}-icon`}
          aria-hidden="true"
          className={`step-icon ${iconKind}${sweepIcon ? " icon-sweep" : ""}`}
        >
          {icon}
        </span>
      )}
      <div className="step-main">
        <div
          data-testid={`${testId}-surface`}
          className="step-surface relative flex min-h-5 items-center gap-2"
        >
          {collapsible ? (
            <button
              ref={buttonRef}
              type="button"
              aria-expanded={open}
              aria-controls={children === undefined ? undefined : bodyId}
              aria-label={toggleLabel}
              onClick={() => onToggle?.()}
              className="step-hit absolute inset-0"
            />
          ) : null}
          {summaryLayer}
          {actions === undefined ? null : (
            <span
              className="step-actions relative z-local flex items-center gap-1"
              onClick={(event) => event.stopPropagation()}
            >
              {actions}
            </span>
          )}
        </div>
        {open && collapsible && children !== undefined ? (
          <div id={bodyId} role="region" className="step-body space-y-0.5 py-1 pl-3">
            {children}
          </div>
        ) : null}
      </div>
    </div>
  );
}
