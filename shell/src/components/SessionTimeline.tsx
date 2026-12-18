import { useCallback, useEffect, useMemo, useState, type RefObject } from "react";
import { deriveTimeline } from "../core/timeline";
import { stampTime } from "../core/time";
import { transcript } from "../core/transcript";
import { useAppStore } from "../stores/app";

interface Props {
  /** 画布滚动容器：刻度的纵向位置与点击定位都相对它量。 */
  scrollerRef: RefObject<HTMLElement>;
}

/**
 * 左侧交互记录时间轴：一条交互一个刻度，纵向位置按该段用户消息在画布里的相对高度。
 * 刻度常态 / hover / 选中三档长度（选中 > hover > 常态），切换有过渡；
 * 预览气泡只在 hover 时出，键盘聚焦只给焦点环。点击刻度把画布滚到该消息。
 */
export default function SessionTimeline({ scrollerRef }: Props) {
  const sessionId = useAppStore((state) => state.currentSessionId);
  const records = useAppStore((state) => state.projection.records);
  const ticks = useMemo(() => deriveTimeline(transcript(records)), [records]);
  const [fractions, setFractions] = useState<readonly (number | null)[]>([]);
  const [hovered, setHovered] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);

  // 换会话：选中态不带到下一段会话。
  useEffect(() => {
    setSelected(null);
    setHovered(null);
  }, [sessionId]);

  // 刻度位置 = 该段用户消息在滚动内容里的相对高度；量不到的行退回等距。
  useEffect(() => {
    const scroller = scrollerRef.current;
    if (scroller === null) return;
    const measure = () => {
      const box = scroller.getBoundingClientRect();
      const total = scroller.scrollHeight;
      setFractions(
        ticks.map((tick) => {
          if (total <= 0) return null;
          const row = scroller.querySelector<HTMLElement>(
            `[data-testid="message-row"][data-seq="${tick.seq}"]`,
          );
          if (row === null) return null;
          const top = row.getBoundingClientRect().top - box.top + scroller.scrollTop;
          return Math.min(1, Math.max(0, top / total));
        }),
      );
    };
    measure();
    const inner = scroller.querySelector<HTMLElement>(".canvas-inner");
    const observer =
      typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    if (observer !== null && inner !== null) observer.observe(inner);
    window.addEventListener("resize", measure);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [ticks, scrollerRef]);

  const jump = useCallback(
    (seq: number) => {
      const scroller = scrollerRef.current;
      if (scroller === null) return;
      const row = scroller.querySelector<HTMLElement>(
        `[data-testid="message-row"][data-seq="${seq}"]`,
      );
      if (row === null) return;
      const top =
        row.getBoundingClientRect().top -
        scroller.getBoundingClientRect().top +
        scroller.scrollTop -
        12;
      scroller.scrollTop = Math.max(0, top);
    },
    [scrollerRef],
  );

  if (ticks.length === 0) return null;

  return (
    <nav data-testid="session-timeline" aria-label="交互记录时间轴" className="timeline-rail">
      {ticks.map((tick, index) => {
        const fraction =
          fractions[index] ?? (ticks.length === 1 ? 0.5 : index / (ticks.length - 1));
        const isSelected = tick.seq === selected;
        return (
          <span
            key={tick.seq}
            data-testid="timeline-slot"
            className="timeline-slot"
            style={{ top: `${fraction * 100}%` }}
          >
            <button
              type="button"
              data-testid="timeline-tick"
              data-seq={tick.seq}
              data-selected={isSelected}
              aria-current={isSelected ? "true" : undefined}
              aria-label={`定位到 ${stampTime(tick.ts ?? "")} 的交互`}
              className="timeline-tick"
              onMouseEnter={() => setHovered(index)}
              onMouseLeave={() => setHovered((current) => (current === index ? null : current))}
              onClick={() => {
                setSelected(tick.seq);
                jump(tick.seq);
              }}
            >
              <span className="timeline-dash" aria-hidden="true" />
            </button>
            {hovered === index ? (
              <span data-testid="timeline-preview" role="tooltip" className="timeline-preview">
                <span data-testid="timeline-time" className="timeline-time">
                  {stampTime(tick.ts ?? "")}
                </span>
                <span data-testid="timeline-user" className="timeline-user">
                  {tick.user}
                </span>
                {tick.answer === null ? null : (
                  <span data-testid="timeline-answer" className="timeline-answer">
                    {tick.answer}
                  </span>
                )}
              </span>
            ) : null}
          </span>
        );
      })}
    </nav>
  );
}
