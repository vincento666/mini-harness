/** 纯图标按钮：可访问名与 tooltip 必填；禁用降不透明度且无 hover 反馈。 */
import Icon, { type IconName } from "./icons";

interface IconButtonProps {
  label: string;
  icon: IconName;
  onClick: () => void;
  disabled?: boolean;
  dense?: boolean;
  busy?: boolean;
  testId?: string;
}

export default function IconButton({
  label,
  icon,
  onClick,
  disabled = false,
  dense = false,
  busy = false,
  testId,
}: IconButtonProps) {
  const geometry = dense ? "h-6 w-6" : "h-8 w-8";
  const tone = disabled
    ? "text-fg-muted opacity-40"
    : "text-fg-muted hover:bg-surface-hover hover:text-fg";
  return (
    <button
      type="button"
      data-testid={testId}
      aria-label={label}
      title={label}
      aria-busy={busy ? true : undefined}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex shrink-0 items-center justify-center rounded ${geometry} ${tone}`}
    >
      <Icon name={icon} />
    </button>
  );
}
