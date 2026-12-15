import { useEffect, useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import { collectUsage, turnUsage, usageCsv, windowOccupancy } from "../core/metering";

interface Props {
  records: readonly EventRecord[];
  sessionId: string | null;
  foldedTurns: number;
  exportEventLog: (sessionId: string) => Promise<readonly EventRecord[]>;
  onClose: () => void;
}

function today(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}${month}${day}`;
}

function shortId(sessionId: string | null): string {
  return sessionId === null ? "session" : sessionId.slice(0, 8);
}

function download(filename: string, text: string, type: string): void {
  const blob = new Blob([text], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

const LEVEL_CLASS: Record<string, string> = {
  normal: "bg-emerald-500",
  amber: "bg-amber-400",
  red: "bg-red-500",
};

function Buckets({ usage }: { usage: { input_uncached: number; cache_read: number; cache_write: number; output: number } }) {
  return (
    <span className="tabular-nums">
      {usage.input_uncached} / {usage.cache_read} / {usage.cache_write} / {usage.output}
    </span>
  );
}

export default function UsageBillPanel({
  records,
  sessionId,
  foldedTurns,
  exportEventLog,
  onClose,
}: Props) {
  const report = useMemo(() => collectUsage(records), [records]);
  const turns = useMemo(() => turnUsage(records), [records]);
  const occupancy = useMemo(() => windowOccupancy(records), [records]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const exportCsv = () => {
    const csv = usageCsv({ sessionId: sessionId ?? "session", report, turns });
    download(`usage-${shortId(sessionId)}-${today()}.csv`, `\ufeff${csv}`, "text/csv;charset=utf-8");
  };

  const exportLog = async () => {
    if (sessionId === null || busy) return;
    setBusy(true);
    setError(null);
    try {
      const all = await exportEventLog(sessionId);
      const body = all.map((record) => JSON.stringify(record)).join("\n");
      download(`events-${shortId(sessionId)}-${today()}.jsonl`, `${body}\n`, "application/x-ndjson");
    } catch {
      setError("事件日志导出失败，请重试");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      data-testid="usage-bill-overlay"
      className="fixed inset-0 z-40 flex items-start justify-center bg-black/60 p-4 pt-16"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="用量账单"
        data-testid="usage-bill"
        className="max-h-[80vh] w-full max-w-3xl overflow-y-auto rounded-lg border border-neutral-700 bg-neutral-950 p-4 text-xs text-neutral-300 shadow-xl"
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-neutral-100">用量账单</h2>
          <button
            type="button"
            data-testid="usage-bill-close"
            className="rounded px-2 py-1 text-neutral-400 hover:text-neutral-100"
            onClick={onClose}
          >
            关闭
          </button>
        </div>

        {foldedTurns > 0 ? (
          <p data-testid="usage-bill-folded-note" className="mb-3 text-amber-400">
            窗口合计：已折叠 {foldedTurns} 轮，更早记录不在当前窗口
          </p>
        ) : null}

        <section className="mb-4 space-y-1">
          <h3 className="text-neutral-400">总量</h3>
          <p data-testid="usage-bill-total" className="flex flex-wrap gap-x-4">
            <span>
              输入{" "}
              <span data-testid="usage-input" className="tabular-nums">
                {report.total.input_uncached}
              </span>
            </span>
            <span>
              缓存读{" "}
              <span data-testid="usage-cache-read" className="tabular-nums">
                {report.total.cache_read}
              </span>
            </span>
            <span>
              缓存写{" "}
              <span data-testid="usage-cache-write" className="tabular-nums">
                {report.total.cache_write}
              </span>
            </span>
            <span>
              输出{" "}
              <span data-testid="usage-output" className="tabular-nums">
                {report.total.output}
              </span>
            </span>
            {report.reasoning > 0 ? (
              <span className="tabular-nums">
                reasoning <span data-testid="usage-reasoning">{report.reasoning}</span>
              </span>
            ) : null}
          </p>
        </section>

        {occupancy === null ? null : (
          <section className="mb-4 space-y-1">
            <h3 className="text-neutral-400">窗口占用</h3>
            <div className="flex items-center gap-2">
              <div
                data-testid="usage-occupancy"
                data-level={occupancy.level}
                data-ratio={occupancy.ratio}
                title={`已用 ${occupancy.used} / window ${occupancy.limit} / reserve ${occupancy.reserve} token`}
                className="relative h-1.5 flex-1 rounded bg-surface-hover"
              >
                <div
                  className={`h-full rounded ${LEVEL_CLASS[occupancy.level]}`}
                  style={{ width: `${Math.round(occupancy.ratio * 100)}%` }}
                />
                <span
                  data-testid="reserve-line"
                  className="absolute top-0 h-full w-px bg-fg-muted"
                  style={{ left: `${occupancy.reserveRatio * 100}%` }}
                />
              </div>
              <span className="tabular-nums">{Math.round(occupancy.ratio * 100)}%</span>
            </div>
          </section>
        )}

        <section className="mb-4">
          <h3 className="mb-1 text-neutral-400">按轮</h3>
          {turns.length === 0 ? (
            <p className="text-neutral-500">暂无</p>
          ) : (
            <table className="w-full text-left">
              <thead className="text-neutral-500">
                <tr>
                  <th className="py-0.5 pr-2">轮</th>
                  <th className="py-0.5 pr-2">步数</th>
                  <th className="py-0.5 pr-2">输入 / 缓存读 / 缓存写 / 输出</th>
                  <th className="py-0.5 pr-2">reasoning</th>
                </tr>
              </thead>
              <tbody>
                {turns.map((turn) => (
                  <tr key={turn.turn_id} data-testid="usage-bill-turn" data-complete={turn.complete}>
                    <td className="py-0.5 pr-2">
                      {turn.index}
                      {turn.complete ? null : (
                        <span data-testid="usage-bill-incomplete" className="ml-1 text-amber-400">
                          不完整
                        </span>
                      )}
                    </td>
                    <td className="py-0.5 pr-2 tabular-nums">{turn.step_ids.length}</td>
                    <td className="py-0.5 pr-2">
                      <Buckets usage={turn.total} />
                    </td>
                    <td className="py-0.5 pr-2 tabular-nums">{turn.reasoning}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <section className="mb-4">
          <h3 className="mb-1 text-neutral-400">按步</h3>
          {report.steps.length === 0 ? (
            <p className="text-neutral-500">暂无</p>
          ) : (
            <table className="w-full text-left">
              <thead className="text-neutral-500">
                <tr>
                  <th className="py-0.5 pr-2">步</th>
                  <th className="py-0.5 pr-2">输入 / 缓存读 / 缓存写 / 输出</th>
                  <th className="py-0.5 pr-2">reasoning</th>
                </tr>
              </thead>
              <tbody>
                {report.steps.map((step) => (
                  <tr key={step.step_id} data-testid="usage-bill-step">
                    <td className="max-w-[16rem] truncate py-0.5 pr-2">{step.step_id}</td>
                    <td className="py-0.5 pr-2">
                      <Buckets usage={step.usage} />
                    </td>
                    <td className="py-0.5 pr-2 tabular-nums">{step.reasoning}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            data-testid="usage-bill-csv"
            className="rounded border border-neutral-700 px-2 py-1 hover:text-neutral-100"
            onClick={exportCsv}
          >
            导出 CSV
          </button>
          <button
            type="button"
            data-testid="usage-bill-log"
            className="rounded border border-neutral-700 px-2 py-1 hover:text-neutral-100 disabled:opacity-50"
            disabled={sessionId === null || busy}
            onClick={() => void exportLog()}
          >
            {busy ? "导出中…" : "导出事件日志"}
          </button>
          <span className="text-neutral-500">事件日志含完整事件内容</span>
        </div>
        {error === null ? null : (
          <p data-testid="usage-log-error" className="mt-2 text-red-400">
            {error}
          </p>
        )}
      </div>
    </div>
  );
}
