import { waitHint, type PhaseView } from "../core/phases";

interface StatusRowProps {
  view: PhaseView;
  sinceMs: number | null;
  nowMs: number;
}

/** 过程状态行：S1 只用静态文本，不做扫光/木棉（S3）。 */
export default function StatusRow({ view, sinceMs, nowMs }: StatusRowProps) {
  const hint =
    view.phase === "awaiting" && sinceMs !== null ? waitHint(Math.max(0, nowMs - sinceMs)) : null;

  return (
    <div
      data-testid="status-row"
      data-phase={view.phase}
      data-seq={view.seq ?? ""}
      className="flex min-h-8 items-center gap-2 rounded border border-neutral-800 px-3 py-2 text-xs text-neutral-400"
    >
      <span>{view.text}</span>
      <span className="text-neutral-600">…</span>
      {view.detail === null ? null : (
        <span className="max-w-[60%] overflow-hidden text-ellipsis whitespace-nowrap text-neutral-600">
          {view.detail}
        </span>
      )}
      {hint === null ? null : (
        <span data-testid="status-hint" className="text-amber-500">
          {hint}
        </span>
      )}
    </div>
  );
}
