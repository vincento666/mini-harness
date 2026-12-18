import { useState } from "react";
import { formatElapsed } from "../core/elapsed";
import { usePhaseClock } from "./usePhaseClock";
import Icon from "./icons";
import ProcessRow from "./ProcessRow";

interface ReasoningRowProps {
  text: string;
  running: boolean;
  seq: number;
  nowMs: number;
  /** 是否是最新正在执行的动作行：只有它带流光。 */
  live?: boolean;
}

/**
 * 思考行三段式：折叠态只留标题行（正文不外露，也不做摘要预览），展开后才渲染全文。
 * 运行中标题带客户端计时，图标用大脑（UAT-B9）。
 */
export default function ReasoningRow({ text, running, seq, nowMs, live }: ReasoningRowProps) {
  const [expanded, setExpanded] = useState(false);
  const elapsed = usePhaseClock(`reasoning:${seq}`, nowMs);
  const shimmer = live ?? running;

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
              className="text-xs tabular-nums text-fg-muted"
            >
              {" · "}
              {formatElapsed(elapsed)}···
            </span>
          ) : null}
        </>
      }
    >
      <div className="max-h-[141px] overflow-y-auto overflow-x-hidden whitespace-pre-wrap break-words text-xs [overflow-wrap:anywhere]">
        {text}
      </div>
    </ProcessRow>
  );
}
