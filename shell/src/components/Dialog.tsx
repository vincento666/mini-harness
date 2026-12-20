/** 居中浮窗：遮罩 + 卡片、Esc / 遮罩 / 关闭按钮关闭、打开时焦点进卡片。 */
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import IconButton from "./IconButton";

interface DialogProps {
  /** 无障碍标题 id：卡片里应有一个对应元素。 */
  labelId: string;
  testId?: string;
  onClose: () => void;
  children: ReactNode;
  /** 关闭按钮是否由卡片自己画（启动弹窗要按 DSH 的按钮规格自己排头部）。 */
  showClose?: boolean;
  /** 卡片自带内边距与滚动：设置面板要自己铺满左右两栏时关掉。 */
  flush?: boolean;
  /** 追加到卡片上的类（宽度、圆角这类单次覆盖）。 */
  cardClassName?: string;
}

const FOCUSABLE =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function Dialog({
  labelId,
  testId,
  onClose,
  children,
  showClose = true,
  flush = false,
  cardClassName,
}: DialogProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const returnFocusRef = useRef<Element | null>(null);

  useEffect(() => {
    returnFocusRef.current = document.activeElement;
    const card = cardRef.current;
    const close =
      card?.querySelector<HTMLElement>('[data-testid="dialog-close"]') ??
      card?.querySelector<HTMLElement>(FOCUSABLE);
    (close ?? card)?.focus();
    return () => {
      const target = returnFocusRef.current;
      if (target instanceof HTMLElement && target.isConnected) target.focus();
    };
  }, []);

  return createPortal(
    <div
      data-testid="dialog-scrim"
      className="fixed inset-0 z-dialog flex items-center justify-center bg-bg-base"
      onMouseDown={(event) => {
        if (event.target !== event.currentTarget) return;
        // 阻止指针默认把焦点移到 body，让卸载清理能把焦点还原给打开前触发器。
        event.preventDefault();
        onClose();
      }}
    >
      <div
        ref={cardRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelId}
        tabIndex={-1}
        data-testid={testId}
        className={`${
          flush
            ? "relative max-h-overlay w-dialog overflow-hidden rounded-panel bg-surface shadow-modal"
            : "max-h-overlay w-dialog overflow-y-auto rounded-lg border border-line bg-surface p-4 shadow-modal"
        }${cardClassName === undefined ? "" : ` ${cardClassName}`}`}
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            onClose();
            return;
          }
          if (event.key !== "Tab") return;
          const card = cardRef.current;
          if (card === null) return;
          const items = Array.from(card.querySelectorAll<HTMLElement>(FOCUSABLE));
          if (items.length === 0) return;
          const first = items[0]!;
          const last = items[items.length - 1]!;
          if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
          } else if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
          }
        }}
      >
        <div
          className={
            flush
              ? "flex h-full min-h-0 flex-col"
              : "mb-2 flex items-start justify-between gap-2"
          }
        >
          <div className={flush ? "min-h-0 flex-1" : "min-w-0 flex-1"}>{children}</div>
          {showClose ? (
            <div className={flush ? "absolute right-3 top-3 z-local" : undefined}>
              <IconButton label="关闭" icon="close" dense onClick={onClose} testId="dialog-close" />
            </div>
          ) : null}
        </div>
      </div>
    </div>,
    document.body,
  );
}
