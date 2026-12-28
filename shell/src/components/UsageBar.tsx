import { useEffect, useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import {
  cacheHitRateText,
  collectUsage,
  sessionRate,
  turnCount,
  usageSum,
  windowOccupancy,
} from "../core/metering";
import { useAppStore } from "../stores/app";
import UsageBillPanel from "./UsageBillPanel";
import Icon from "./icons";

interface Props {
  records: readonly EventRecord[];
  sessionId: string | null;
  foldedTurns: number;
  openNonce?: number;
}

interface RateLabel {
  text: string;
  running: boolean;
}

/** 底部统计是整段会话的总平均，与总标题行上的「本轮」速率分开。 */
function rateOf(records: readonly EventRecord[]): RateLabel | null {
  const rate = sessionRate(records);
  if (rate.tokensPerSecond === null) return rate.running ? { text: "…", running: true } : null;
  return { text: `会话均值 ${rate.tokensPerSecond} tok/s`, running: rate.running };
}

function levelClass(level: string): string {
  return level === "amber" ? "warn" : level === "red" ? "text-red-400" : "";
}

/** 圆圈进度环：15px，3px 描边，半径 5.5；剩余比例走 stroke-dashoffset。 */
function ContextRing({ ratio, level, title }: { ratio: number; level: string; title: string }) {
  const circumference = 2 * Math.PI * 5.5;
  const clamped = Math.max(0, Math.min(1, ratio));
  return (
    <span
      className={`ctx-ring ${levelClass(level)}`}
      title={title}
      data-testid="usage-occupancy-percent"
      data-level={level}
    >
      <svg viewBox="0 0 15 15" aria-hidden="true">
        <circle cx="7.5" cy="7.5" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.22" />
        <circle
          cx="7.5"
          cy="7.5"
          r="5.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeDasharray={`${circumference.toFixed(2)} ${circumference.toFixed(2)}`}
          strokeDashoffset={(circumference * (1 - clamped)).toFixed(2)}
          transform="rotate(-90 7.5 7.5)"
        />
      </svg>
      <span>{Math.round(clamped * 100)}%</span>
    </span>
  );
}

export default function UsageBar({ records, sessionId, foldedTurns, openNonce = 0 }: Props) {
  const report = useMemo(() => collectUsage(records), [records]);
  const occupancy = useMemo(() => windowOccupancy(records), [records]);
  const turns = useMemo(() => turnCount(records), [records]);
  const rate = useMemo(() => rateOf(records), [records]);
  const exportEventLog = useAppStore((state) => state.exportEventLog);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (openNonce > 0) setOpen(true);
  }, [openNonce]);

  const title =
    occupancy === null
      ? undefined
      : `已用 ${occupancy.used} / window ${occupancy.limit} / reserve ${occupancy.reserve} token`;

  const rateSpan =
    rate === null ? null : (
      <span data-testid="usage-rate" data-state={rate.running ? "running" : "settled"}>
        {rate.text}
      </span>
    );

  return (
    <div
      data-testid="usage-bar"
      data-has-usage={report.hasUsage}
      className="usage"
    >
      {!report.hasUsage ? (
        <>
          <span data-testid="usage-empty">—</span>
          {rateSpan}
        </>
      ) : (
        <button
          type="button"
          data-testid="usage-toggle"
          className="usage-toggle"
          onClick={() => setOpen(true)}
        >
          {/* 三组各带图标：轮/步/速率（时钟）、总量与缓存（数据库）、占用（圆环）。 */}
          <span data-testid="usage-group-speed" className="usage-group">
            <Icon name="clock" size={13} />
            <span data-testid="usage-turns">{turns} 轮</span>
            <span data-testid="usage-steps">{report.steps.length} 步</span>
            {rateSpan === null ? null : (
              <>
                <span className="sep" aria-hidden="true">
                  ·
                </span>
                {rateSpan}
              </>
            )}
          </span>
          <span data-testid="usage-group-tokens" className="usage-group">
            <Icon name="database" size={13} />
            <span data-testid="usage-total">{usageSum(report.total)} tok</span>
            <span className="sep" aria-hidden="true">
              ·
            </span>
            <span data-testid="usage-cache-hit">缓存 {cacheHitRateText(report.total)}</span>
          </span>
          {occupancy === null || title === undefined ? null : (
            <span data-testid="usage-group-context" className="usage-group">
              <ContextRing ratio={occupancy.ratio} level={occupancy.level} title={title} />
              {occupancy.level === "red" ? (
                <span data-testid="occupancy-risk" className="text-red-400">
                  超窗风险
                </span>
              ) : null}
            </span>
          )}
          {foldedTurns > 0 ? (
            <span data-testid="usage-group-folded" className="usage-group">
              <span data-testid="usage-folded">窗口合计 · 已折叠 {foldedTurns} 轮</span>
            </span>
          ) : null}
        </button>
      )}

      {open ? (
        <UsageBillPanel
          records={records}
          sessionId={sessionId}
          foldedTurns={foldedTurns}
          exportEventLog={exportEventLog}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </div>
  );
}
