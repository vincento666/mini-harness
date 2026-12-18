import { useEffect, useRef, useState } from "react";
import { formatElapsed } from "../core/elapsed";
import { usePhaseClock } from "./usePhaseClock";
import Icon from "./icons";
import ProcessRow from "./ProcessRow";

function lines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
}

function firstLine(text: string): string {
  return lines(text)[0] ?? "";
}

function latestLine(text: string): string {
  const all = lines(text);
  return all.length === 0 ? "" : all[all.length - 1];
}

interface ReasoningRowProps {
  text: string;
  running: boolean;
  seq: number;
  nowMs: number;
  /** 是否是最新正在执行的动作行：只有它带流光。 */
  live?: boolean;
}

/**
 * 思考行三段式：流式跟随最新非空行，展开后停止跟随，定稿后回到首行摘要。
 * 运行中标题带客户端计时（锚在首次见到该行时），图标用大脑（UAT-B9）。
 */
export default function ReasoningRow({ text, running, seq, nowMs, live }: ReasoningRowProps) {
  const [expanded, setExpanded] = useState(false);
  const summaryRef = useRef<HTMLSpanElement>(null);
  const elapsed = usePhaseClock(`reasoning:${seq}`, nowMs);
  const shimmer = live ?? running;

  const summary = running && !expanded ? latestLine(text) : firstLine(text);

  useEffect(() => {
    if (!running || expanded) return;
    const element = summaryRef.current;
    if (element !== null) element.scrollLeft = element.scrollWidth;
  }, [running, expanded, summary]);

  return (
    <ProcessRow
      testId="reasoning-row"
      data={{ running, seq }}
      icon={<Icon name="brain" size={16} />}
      iconKind="reasoning"
      live={running}
      toggleLabel={expanded ? "收起思考过程" : "展开思考过程"}
      expanded={expanded}
      onToggle={() => setExpanded((value) => !value)}
      summary={
        <>
          <span
            data-testid="reasoning-row-title"
            aria-live="polite"
            className={shimmer ? "status-shimmer" : "text-fg-muted"}
          >
            {running ? "正在思考" : "已深度思考"}
          </span>
          {running && elapsed !== null ? (
            <span
              data-testid="reasoning-row-clock"
              aria-hidden="true"
              className="shrink-0 text-xs tabular-nums text-fg-muted"
            >
              {" · "}
              {formatElapsed(elapsed)}···
            </span>
          ) : null}
          {expanded ? null : (
            <span ref={summaryRef} className="min-w-0 flex-1 overflow-hidden whitespace-nowrap">
              {summary}
            </span>
          )}
        </>
      }
    >
      <div className="max-h-[141px] overflow-y-auto overflow-x-hidden whitespace-pre-wrap break-words text-xs [overflow-wrap:anywhere]">
        {text}
      </div>
    </ProcessRow>
  );
}
