import { useState } from "react";
import type { TranscriptRow } from "../core/transcript";
import Chevron from "./Chevron";

type CompactionRow = Extract<TranscriptRow, { kind: "compaction" }>;

export default function CompactionRowView({ row }: { row: CompactionRow }) {
  const [open, setOpen] = useState(false);
  const valid = row.count !== null && row.tokensBefore !== null && row.tokensAfter !== null;
  const expandable = row.expandable && row.summary !== null;

  return (
    <div
      data-testid="compaction-row"
      data-seq={row.seq}
      data-expandable={expandable}
      className="rounded border border-neutral-800 bg-surface-raised/40 px-3 py-2 text-xs text-neutral-500"
    >
      <button
        type="button"
        data-testid="compaction-header"
        disabled={!expandable}
        className="compaction-header flex w-full items-center gap-2 text-left disabled:cursor-default"
        onClick={() => {
          if (expandable) setOpen((value) => !value);
        }}
      >
        <span className="compaction-title-group">
          <span className="compaction-title">已压缩</span>
          {expandable ? <Chevron open={open} testId="compaction-chevron" /> : null}
        </span>
        {valid && open ? (
          <span className="compaction-count">
            {row.count} 条 · {row.tokensBefore} → {row.tokensAfter} token
          </span>
        ) : null}
      </button>
      {open && row.summary !== null ? (
        <div
          data-testid="compaction-summary"
          className="mt-1 whitespace-pre-wrap break-words border-t border-neutral-800 pt-1 text-neutral-400 [overflow-wrap:anywhere]"
        >
          {row.summary}
        </div>
      ) : null}
    </div>
  );
}
