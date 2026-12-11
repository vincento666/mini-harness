import { useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import { collectUsage, windowOccupancy } from "../core/metering";

interface Props {
  records: readonly EventRecord[];
}

const LEVEL_CLASS: Record<string, string> = {
  normal: "bg-emerald-500",
  amber: "bg-amber-400",
  red: "bg-red-500",
};

export default function UsageBar({ records }: Props) {
  const report = useMemo(() => collectUsage(records), [records]);
  const occupancy = useMemo(() => windowOccupancy(records), [records]);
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
          className="flex flex-wrap items-center gap-x-3 py-0.5 text-left hover:text-neutral-300"
          onClick={() => setOpen((value) => !value)}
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

      {occupancy === null ? null : (
        <div className="flex min-w-[10rem] flex-1 items-center gap-2">
          <div
            data-testid="usage-occupancy"
            data-level={occupancy.level}
            data-ratio={occupancy.ratio}
            title={`${occupancy.used} / ${occupancy.limit} token`}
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

      {open && report.hasUsage ? (
        <div data-testid="usage-steps" className="w-full space-y-0.5 text-neutral-600">
          {report.steps.map((step) => (
            <div key={step.step_id}>
              {step.step_id}：{step.usage.input_uncached} / {step.usage.cache_read} /{" "}
              {step.usage.cache_write} / {step.usage.output}
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
