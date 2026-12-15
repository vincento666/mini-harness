/** 居中浮窗：遮罩 + 卡片、Esc / 遮罩 / 关闭按钮关闭、打开时焦点进卡片。 */
import { useEffect, useRef, type ReactNode } from "react";
import IconButton from "./IconButton";

interface DialogProps {
  /** 无障碍标题 id：卡片里应有一个对应元素。 */
  labelId: string;
  /** 由内容自己承担 `role="dialog"`（如 `settings-panel`）时置 false，避免嵌套两个 dialog。 */
  ownDialogRole?: boolean;
  testId?: string;
  onClose: () => void;
  children: ReactNode;
}

const FOCUSABLE =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export default function Dialog({
  labelId,
  ownDialogRole = true,
  testId,
  onClose,
  children,
}: DialogProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const returnFocusRef = useRef<Element | null>(null);

  useEffect(() => {
    returnFocusRef.current = document.activeElement;
    const card = cardRef.current;
    const first = card?.querySelector<HTMLElement>(FOCUSABLE);
    (first ?? card)?.focus();
    return () => {
      const target = returnFocusRef.current;
      if (target instanceof HTMLElement && target.isConnected) target.focus();
    };
  }, []);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        ref={cardRef}
        role={ownDialogRole ? "dialog" : undefined}
        aria-modal={ownDialogRole ? "true" : undefined}
        aria-labelledby={ownDialogRole ? labelId : undefined}
        tabIndex={-1}
        data-testid={testId}
        className="max-h-[80vh] w-[min(560px,calc(100vw-32px))] overflow-y-auto rounded-lg border border-line bg-surface p-4 shadow-2xl"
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
        <div className="mb-2 flex items-start justify-between gap-2">
          <div className="min-w-0 flex-1">{children}</div>
          <IconButton label="关闭" icon="close" dense onClick={onClose} testId="dialog-close" />
        </div>
      </div>
    </div>
  );
}
