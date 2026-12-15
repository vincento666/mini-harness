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

function levelText(level: string): string {
  return level === "amber" ? "text-amber-400" : level === "red" ? "text-red-400" : "";
}

export default function UsageBar({ records, sessionId, foldedTurns }: Props) {
  const report = useMemo(() => collectUsage(records), [records]);
  const occupancy = useMemo(() => windowOccupancy(records), [records]);
  const turns = useMemo(() => turnCount(records), [records]);
  const rate = useMemo(() => rateOf(records), [records]);
  const exportEventLog = useAppStore((state) => state.exportEventLog);
  const [open, setOpen] = useState(false);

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
      className="flex flex-wrap items-center gap-x-2 gap-y-0.5 px-2 py-[1px] text-xs text-fg-muted tabular-nums"
    >
      {!report.hasUsage ? (
        <>
          <span data-testid="usage-empty">—</span>
          {rateSpan}
        </>
      ) : (
        <>
          <button
            type="button"
            data-testid="usage-toggle"
            className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-left hover:text-fg-secondary"
            onClick={() => setOpen(true)}
          >
            <span data-testid="usage-turns">{turns} 轮</span>
            <span data-testid="usage-steps">{report.steps.length} 步</span>
            {rateSpan === null ? null : (
              <>
                <span aria-hidden="true">·</span>
                {rateSpan}
              </>
            )}
            <span aria-hidden="true">·</span>
            <span data-testid="usage-total">{usageSum(report.total)} tok</span>
            <span aria-hidden="true">·</span>
            <span data-testid="usage-cache-hit">缓存 {cacheHitRateText(report.total)}</span>
            {occupancy === null ? null : (
              <>
                <span aria-hidden="true">·</span>
                <span
                  data-testid="usage-occupancy-percent"
                  data-level={occupancy.level}
                  title={`已用 ${occupancy.used} / window ${occupancy.limit} / reserve ${occupancy.reserve} token`}
                  className={levelText(occupancy.level)}
                >
                  ◷{Math.round(occupancy.ratio * 100)}%
                </span>
                {occupancy.level === "red" ? (
                  <span data-testid="occupancy-risk" className="text-red-400">
                    超窗风险
                  </span>
                ) : null}
              </>
            )}
          </button>
          {foldedTurns > 0 ? (
            <>
              <span aria-hidden="true">·</span>
              <span data-testid="usage-folded">窗口合计 · 已折叠 {foldedTurns} 轮</span>
            </>
          ) : null}
        </>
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
