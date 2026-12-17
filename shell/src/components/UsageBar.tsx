import { useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import {
  cacheHitRateText,
  collectUsage,
  latestRate,
  turnCount,
  usageSum,
  windowOccupancy,
} from "../core/metering";
import { useAppStore } from "../stores/app";
import UsageBillPanel from "./UsageBillPanel";

interface Props {
  records: readonly EventRecord[];
  sessionId: string | null;
  foldedTurns: number;
}

interface RateLabel {
  text: string;
  running: boolean;
}

function rateOf(records: readonly EventRecord[]): RateLabel | null {
  const rate = latestRate(records);
  if (rate === null) return null;
  if (!rate.running && rate.output === null) return null;
  const text = rate.running
    ? "…"
    : rate.reasoning !== null && rate.text !== null
      ? `思考 ${rate.reasoning} tok/s · 正文 ${rate.text} tok/s`
      : `${rate.output} tok/s`;
  return { text, running: rate.running };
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

export default function UsageBar({ records, sessionId, foldedTurns }: Props) {
  const report = useMemo(() => collectUsage(records), [records]);
  const occupancy = useMemo(() => windowOccupancy(records), [records]);
  const turns = useMemo(() => turnCount(records), [records]);
  const rate = useMemo(() => rateOf(records), [records]);
  const exportEventLog = useAppStore((state) => state.exportEventLog);
  const [open, setOpen] = useState(false);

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
          className="flex flex-wrap items-center justify-center gap-x-2 gap-y-0.5 text-center hover:text-fg-secondary"
          onClick={() => setOpen(true)}
        >
          <span data-testid="usage-turns">{turns} 轮</span>
          <span className="sep" aria-hidden="true">
            ·
          </span>
          <span data-testid="usage-steps">{report.steps.length} 步</span>
          {rateSpan === null ? null : (
            <>
              <span className="sep" aria-hidden="true">
                ·
              </span>
              {rateSpan}
            </>
          )}
          <span className="sep" aria-hidden="true">
            ·
          </span>
          <span data-testid="usage-total">{usageSum(report.total)} tok</span>
          <span className="sep" aria-hidden="true">
            ·
          </span>
          <span data-testid="usage-cache-hit">缓存 {cacheHitRateText(report.total)}</span>
          {occupancy === null || title === undefined ? null : (
            <>
              <span className="sep" aria-hidden="true">
                ·
              </span>
              <ContextRing ratio={occupancy.ratio} level={occupancy.level} title={title} />
            </>
          )}
          {occupancy !== null && occupancy.level === "red" ? (
            <span data-testid="occupancy-risk" className="text-red-400">
              超窗风险
            </span>
          ) : null}
          {foldedTurns > 0 ? (
            <>
              <span className="sep" aria-hidden="true">
                ·
              </span>
              <span data-testid="usage-folded">窗口合计 · 已折叠 {foldedTurns} 轮</span>
            </>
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
