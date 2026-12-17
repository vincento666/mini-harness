import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { formatDuration, formatElapsed } from "../core/elapsed";
import {
  interactionDurationMs,
  interactionMeta,
  type InteractionView,
} from "../core/interactions";
import type { RateSummary } from "../core/metering";
import type { PhaseView } from "../core/phases";
import Icon from "./icons";

interface InteractionGroupProps {
  view: InteractionView;
  open: boolean;
  onToggle: () => void;
  nowMs: number;
  /** 本轮平均输出速率；收起态与展开态都显示在同一行最右。 */
  rate?: RateSummary | null;
  /** 运行中的实际动作（正在运行命令 / 正在思考…）；标题按它显示，不再写「执行中」。 */
  phase?: PhaseView | null;
  children?: ReactNode;
}

/**
 * 一次交互的总标题：人类消息到最终总结之间的执行内容收在它下面。
 * 进行中展开（看得到正在跑的那一轮），结束态默认收起；指标、本轮速率、箭头同一行。
 */
export default function InteractionGroup({
  view,
  open,
  onToggle,
  nowMs,
  rate = null,
  phase = null,
  children,
}: InteractionGroupProps) {
  const bodyId = useId();
  const titleRef = useRef<HTMLButtonElement>(null);
  // 收起态只留标题、箭头与行尾的回合平均速率；操作统计（轮/步/工具/文件/读写命令）展开才给。
  const metrics = open ? interactionMeta(view) : [];
  const state = view.running ? "running" : view.interrupted ? "interrupted" : "done";
  // 运行中标题就是当前动作（相位）；没有相位才回落到「交互进行中」。
  const title = view.running
    ? (phase?.text ?? "交互进行中")
    : view.interrupted
      ? "交互已中断"
      : `已完成，用时 ${formatDuration(interactionDurationMs(view, nowMs))}`;
  // 原先「执行中」那一行的秒数挪到这一行右侧。
  const elapsedText = view.running
    ? formatElapsed(interactionDurationMs(view, nowMs))
    : null;
  const rateText =
    rate === null
      ? null
      : rate.tokensPerSecond === null
        ? rate.running
          ? "…"
          : null
        : `${rate.tokensPerSecond} token/s`;

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || !open) return;
    event.stopPropagation();
    onToggle();
    titleRef.current?.focus();
  };

  return (
    <div
      data-testid="interaction-group"
      data-index={view.index}
      data-state={state}
      className={`interaction${open ? " is-open" : ""}${view.running ? " sweep-host" : ""}`}
      onKeyDown={onKeyDown}
    >
      <div
        className="interaction-head min-h-6"
        onClick={(event) => {
          if ((event.target as Element).closest("button") !== null) return;
          onToggle();
        }}
      >
        <span data-testid="interaction-mark" aria-hidden="true" className="interaction-mark">
          <Icon name="brain" size={16} />
        </span>
        <button
          ref={titleRef}
          type="button"
          data-testid="interaction-title"
          aria-expanded={open}
          aria-controls={bodyId}
          aria-label={open ? "收起这次交互" : "展开这次交互"}
          className="interaction-title"
          onClick={onToggle}
        >
          {title}
        </button>
        {metrics.length === 0 ? null : (
          <>
            <span data-testid="interaction-sep" aria-hidden="true" className="interaction-sep">
              |
            </span>
            <span data-testid="interaction-metrics" className="interaction-metrics">
              {metrics.map((metric) => (
                <span
                  key={metric.key}
                  data-testid={`interaction-metric-${metric.key}`}
                  className="interaction-metric"
                >
                  {metric.text}
                </span>
              ))}
            </span>
          </>
        )}
        {elapsedText === null ? null : (
          <span data-testid="interaction-elapsed" className="interaction-elapsed">
            {elapsedText}
          </span>
        )}
        <span className="turn-chev" aria-hidden="true">
          <svg
            viewBox="0 0 16 16"
            width="12"
            height="12"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.7"
          >
            <path d="m4 6 4 4 4-4" />
          </svg>
        </span>
        {/* 行尾恒为回合平均速率（收起态唯一的统计信息；展开态与统计块并存）。 */}
        {rateText === null ? null : (
          <span
            data-testid="interaction-rate"
            data-state={rate?.running === true ? "running" : "settled"}
            className="interaction-rate"
            title="回合平均输出速率：输出 token ÷ 生成时长"
          >
            {rateText}
          </span>
        )}
      </div>
      {open ? (
        <div id={bodyId} role="region" data-testid="interaction-body" className="interaction-body">
          {children}
        </div>
      ) : null}
    </div>
  );
}
