/** 纯图标按钮：可访问名与 tooltip 必填；禁用降不透明度且无 hover 反馈。 */
import type { MouseEvent } from "react";
import Icon, { type IconName } from "./icons";

interface IconButtonProps {
  label: string;
  icon: IconName;
  onClick: (event: MouseEvent<HTMLButtonElement>) => void;
  disabled?: boolean;
  dense?: boolean;
  busy?: boolean;
  tone?: "muted" | "primary" | "danger";
  testId?: string;
}

export default function IconButton({
  label,
  icon,
  onClick,
  disabled = false,
  dense = false,
  busy = false,
  tone = "muted",
  testId,
}: IconButtonProps) {
  const geometry = dense ? "h-6 w-6" : "h-8 w-8";
  const palette = {
    muted: "text-fg-muted hover:bg-surface-hover hover:text-fg",
    primary: "bg-fg text-surface hover:opacity-90",
    danger: "text-red-300 hover:bg-surface-hover",
  }[tone];
  const toneClass = disabled ? "text-fg-muted opacity-40" : palette;
  return (
    <button
      type="button"
      data-testid={testId}
      aria-label={label}
      title={label}
      aria-busy={busy ? true : undefined}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex shrink-0 items-center justify-center rounded ${geometry} ${toneClass}`}
    >
      <Icon name={icon} />
    </button>
  );
}
