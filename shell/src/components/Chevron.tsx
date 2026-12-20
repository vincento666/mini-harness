interface ChevronProps {
  /** 展开态：折叠指向右（›），展开指向下（⌄）。 */
  open: boolean;
  testId?: string;
  className?: string;
}

/**
 * 主会话区所有 disclosure 共用的折叠箭头：12px 盒、1.7 描边、label-tertiary。
 * 方向只由 `is-open` 决定，不出现左向或向上箭头。
 */
export default function Chevron({ open, testId, className }: ChevronProps) {
  return (
    <svg
      data-testid={testId}
      aria-hidden="true"
      viewBox="0 0 16 16"
      width="12"
      height="12"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`collapse-chev${open ? " is-open" : ""}${className === undefined ? "" : ` ${className}`}`}
    >
      <path d="M6 3l5 5-5 5" />
    </svg>
  );
}
