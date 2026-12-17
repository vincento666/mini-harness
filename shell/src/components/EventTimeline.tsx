import { useEffect, useState } from "react";
import type { EventRecord } from "../core/events";

const ALL_TYPES = "";

function summaryOf(record: EventRecord): string {
  const text = JSON.stringify(record.payload);
  return text.length > 80 ? `${text.slice(0, 80)}…` : text;
}

interface Props {
  records: readonly EventRecord[];
  /** 从画布消息跳过来的目标 seq：切到该行并展开。 */
  focusSeq: number | null;
}

export default function EventTimeline({ records, focusSeq }: Props) {
  const [filter, setFilter] = useState(ALL_TYPES);
  const [expanded, setExpanded] = useState<ReadonlySet<number>>(new Set());

  useEffect(() => {
    if (focusSeq === null) return;
    setFilter(ALL_TYPES);
    setExpanded((current) => new Set(current).add(focusSeq));
  }, [focusSeq]);

  const types = [...new Set(records.map((record) => record.type))].sort();
  const visible =
    filter === ALL_TYPES ? records : records.filter((record) => record.type === filter);

  return (
    <div className="space-y-1">
      <label className="flex items-center gap-2 pb-1 text-xs text-neutral-500">
        类型
        <select
          data-testid="event-filter"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          className="rounded border border-line-strong bg-surface px-2 py-1 text-xs text-neutral-200"
        >
          <option value={ALL_TYPES}>全部</option>
          {types.map((type) => (
            <option key={type} value={type}>
              {type}
            </option>
          ))}
        </select>
      </label>

      {visible.length === 0 ? (
        <p data-testid="event-empty" className="text-xs text-neutral-500">
          暂无事件
        </p>
      ) : null}

      {visible.map((record) => {
        const open = expanded.has(record.seq);
        return (
          <div
            key={record.seq}
            data-testid="event-row"
            data-seq={record.seq}
            data-type={record.type}
            data-expanded={open}
            className="rounded border border-neutral-900 bg-surface/60 px-2 py-1 text-xs"
          >
            <button
              data-testid="event-toggle"
              type="button"
              aria-expanded={open}
              className="flex w-full items-center gap-2 text-left"
              onClick={() => {
                setExpanded((current) => {
                  const next = new Set(current);
                  if (next.has(record.seq)) next.delete(record.seq);
                  else next.add(record.seq);
                  return next;
                });
              }}
            >
              <span className="w-10 shrink-0 text-neutral-500">#{record.seq}</span>
              <span className="shrink-0 text-neutral-300">{record.type}</span>
              <span className="truncate text-neutral-600">{summaryOf(record)}</span>
              {/* 展开/折叠指示箭头：与画布里的轮次行同一套视觉（UAT-B12a）。 */}
              <svg
                aria-hidden="true"
                data-testid="event-chevron"
                viewBox="0 0 16 16"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.7"
                className={`ml-auto size-3 shrink-0 text-neutral-600 transition-transform ${
                  open ? "rotate-90" : ""
                }`}
              >
                <path d="M6 3l5 5-5 5" />
              </svg>
            </button>
            {open ? (
              <pre
                data-testid="event-json"
                className="mt-1 overflow-x-auto whitespace-pre-wrap text-11 text-neutral-400"
              >
                {JSON.stringify(record, null, 2)}
              </pre>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
