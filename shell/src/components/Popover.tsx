/** 锚定浮层：固定在触发器下方，点击外部 / Esc / 侧栏滚动都关闭。 */
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";

interface PopoverProps {
  /** 触发器的视口矩形（`event.currentTarget.getBoundingClientRect()`）。 */
  anchor: DOMRect;
  /** `above` 用于靠近视口底部的 composer 控件。 */
  placement?: "below" | "above";
  onClose: () => void;
  testId?: string;
  children: ReactNode;
}

const GAP = 4;
const MARGIN = 8;

export default function Popover({
  anchor,
  placement = "below",
  onClose,
  testId,
  children,
}: PopoverProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [left, setLeft] = useState(anchor.left);
  const [top, setTop] = useState(anchor.bottom + GAP);

  // 右越界时向左收；`above` 按实际高度向上量。只在挂载后算一次。
  useLayoutEffect(() => {
    const node = ref.current;
    if (node === null) return;
    const viewport = document.documentElement.clientWidth;
    setLeft(Math.max(MARGIN, Math.min(anchor.left, viewport - node.offsetWidth - MARGIN)));
    setTop(placement === "above" ? anchor.top - node.offsetHeight - GAP : anchor.bottom + GAP);
  }, [anchor.left, anchor.top, anchor.bottom, placement]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    function onPointer(event: MouseEvent) {
      const node = ref.current;
      const target = event.target as Node | null;
      if (node === null || target === null) return;
      if (node.contains(target)) return;
      // 触发器自己负责开合：点在它身上不算「外部」。
      if (target instanceof Element && target.closest("[data-popover-anchor]") !== null) return;
      onClose();
    }
    function onScroll() {
      onClose();
    }
    window.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("scroll", onScroll, true);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("scroll", onScroll, true);
    };
  }, [onClose]);

  return (
    <div
      ref={ref}
      role="menu"
      data-testid={testId}
      style={{ position: "fixed", left, top, zIndex: 40 }}
      className="min-w-40 rounded-lg border border-line bg-surface-raised p-1 shadow-panel"
    >
      {children}
    </div>
  );
}
