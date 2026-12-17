import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { formatDuration } from "../core/elapsed";
import {
  interactionDurationMs,
  interactionMeta,
  interactionSummaryMeta,
  type InteractionView,
} from "../core/interactions";
import type { RateSummary } from "../core/metering";
import Icon from "./icons";

interface InteractionGroupProps {
  view: InteractionView;
  open: boolean;
  onToggle: () => void;
  nowMs: number;
  /** 本轮平均输出速率；收起态与展开态都显示在同一行最右。 */
  rate?: RateSummary | null;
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
  children,
}: InteractionGroupProps) {
  const bodyId = useId();
  const titleRef = useRef<HTMLButtonElement>(null);
  const metrics = open ? interactionMeta(view) : interactionSummaryMeta(view);
  const state = view.running ? "running" : view.interrupted ? "interrupted" : "done";
  // 收起态就是 dsh 的一行内联文字：状态 + 用时，指标只留需求点名的两项。
  const title = view.running
    ? "交互进行中"
    : view.interrupted
      ? "交互已中断"
      : `已完成，用时 ${formatDuration(interactionDurationMs(view, nowMs))}`;
  const rateText =
    rate === null
      ? null
      : rate.tokensPerSecond === null
        ? rate.running
          ? "…"
          : null
        : `本轮 ${rate.tokensPerSecond} tok/s`;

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
        {rateText === null ? null : (
          <span
            data-testid="interaction-rate"
            data-state={rate?.running === true ? "running" : "settled"}
            className="interaction-rate"
            title="本轮平均输出速率：输出 token ÷ 生成时长"
          >
            {rateText}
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
      </div>
      {open ? (
        <div id={bodyId} role="region" data-testid="interaction-body" className="interaction-body">
          {children}
        </div>
      ) : null}
    </div>
  );
}
