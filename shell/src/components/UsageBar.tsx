import { useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import { collectUsage, latestRate, windowOccupancy } from "../core/metering";
import { useAppStore } from "../stores/app";
import UsageBillPanel from "./UsageBillPanel";

interface Props {
  records: readonly EventRecord[];
  sessionId: string | null;
  foldedTurns: number;
}

const LEVEL_CLASS: Record<string, string> = {
  normal: "bg-emerald-500",
  amber: "bg-amber-400",
  red: "bg-red-500",
};

function RateText({ records }: { records: readonly EventRecord[] }) {
  const rate = useMemo(() => latestRate(records), [records]);
  if (rate === null) return null;
  if (!rate.running && rate.output === null) return null;
  const text = rate.running
    ? "…"
    : rate.reasoning !== null && rate.text !== null
      ? `思考 ${rate.reasoning} tok/s · 正文 ${rate.text} tok/s`
      : `${rate.output} tok/s`;
  return (
    <span data-testid="usage-rate" data-state={rate.running ? "running" : "settled"}>
      {text}
    </span>
  );
}

export default function UsageBar({ records, sessionId, foldedTurns }: Props) {
  const report = useMemo(() => collectUsage(records), [records]);
  const occupancy = useMemo(() => windowOccupancy(records), [records]);
  const exportEventLog = useAppStore((state) => state.exportEventLog);
  const [open, setOpen] = useState(false);

  return (
    <div
      data-testid="usage-bar"
      data-has-usage={report.hasUsage}
      className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-neutral-500"
    >
      {!report.hasUsage ? (
        <span data-testid="usage-empty">—</span>
      ) : (
        <button
          type="button"
          data-testid="usage-toggle"
          className="flex flex-wrap items-center gap-x-3 py-1 text-left hover:text-neutral-300"
          onClick={() => setOpen(true)}
        >
          <span>
            输入 <span data-testid="usage-input">{report.total.input_uncached}</span>
          </span>
          <span>
            缓存读 <span data-testid="usage-cache-read">{report.total.cache_read}</span>
          </span>
          <span>
            缓存写 <span data-testid="usage-cache-write">{report.total.cache_write}</span>
          </span>
          <span>
            输出 <span data-testid="usage-output">{report.total.output}</span>
          </span>
          {report.reasoning > 0 ? (
            <span data-testid="usage-reasoning">（含 reasoning {report.reasoning}）</span>
          ) : null}
        </button>
      )}

      <RateText records={records} />

      {foldedTurns > 0 ? (
        <span data-testid="usage-folded">窗口合计 · 已折叠 {foldedTurns} 轮</span>
      ) : null}

      {occupancy === null ? null : (
        <div className="flex min-w-[10rem] flex-1 items-center gap-2">
          <div
            data-testid="usage-occupancy"
            data-level={occupancy.level}
            data-ratio={occupancy.ratio}
            title={`已用 ${occupancy.used} / window ${occupancy.limit} / reserve ${occupancy.reserve} token`}
            className="relative h-1.5 flex-1 rounded bg-neutral-800"
          >
            <div
              className={`h-full rounded ${LEVEL_CLASS[occupancy.level]}`}
              style={{ width: `${Math.round(occupancy.ratio * 100)}%` }}
            />
            <span
              data-testid="reserve-line"
              className="absolute top-0 h-full w-px bg-neutral-400"
              style={{ left: `${occupancy.reserveRatio * 100}%` }}
            />
          </div>
          {occupancy.level === "red" ? (
            <span data-testid="occupancy-risk" className="text-red-400">
              超窗风险
            </span>
          ) : null}
        </div>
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
