import { useState } from "react";
import type { FileDiff } from "../core/files";
import type { ToolCard } from "../core/tools";
import { useAppStore } from "../stores/app";

const ICONS: Record<ToolCard["intent"], string> = {
  terminal: "$",
  read: "▤",
  diff: "±",
  search: "⌕",
  generic: "•",
};

const COLORS: Record<ToolCard["status"], string> = {
  running: "text-neutral-400",
  ok: "text-neutral-300",
  failed: "text-red-300",
  cancelled: "text-amber-300",
};

interface ToolRowProps {
  card: ToolCard;
  seq: number;
  diff?: FileDiff;
}

export default function ToolRow({ card, seq, diff }: ToolRowProps) {
  const [expanded, setExpanded] = useState(false);
  const selectTool = useAppStore((state) => state.selectTool);
  const openRightRail = useAppStore((state) => state.openRightRail);
  const setDiffSelection = useAppStore((state) => state.setDiffSelection);
  const stat = diff === undefined ? card.stat : `+${diff.added} −${diff.removed}`;
  const showStat = stat !== null && stat !== "+0 −0";

  return (
    <div
      data-testid="tool-row"
      data-name={card.name}
      data-status={card.status}
      data-call-id={card.callId}
      data-subagent={card.name === "subagent"}
      className="rounded border border-neutral-800 text-xs"
    >
      <div className="flex items-center gap-2 px-3 py-2">
        <button
          type="button"
          aria-expanded={expanded}
          aria-controls={`tool-body-${seq}`}
          onClick={() => setExpanded((value) => !value)}
          className="flex min-w-0 flex-1 items-center gap-2 text-left"
        >
          <span aria-hidden="true" className="text-neutral-500">
            {expanded ? "▾" : "▸"}
          </span>
          <span aria-hidden="true" className="text-neutral-500">
            {ICONS[card.intent]}
          </span>
          <span className="shrink-0 text-neutral-500">{card.name}</span>
          <span className={`truncate ${COLORS[card.status]}`}>{card.summary}</span>
          {card.detail === null ? null : (
            <span className="truncate text-neutral-600">{card.detail}</span>
          )}
          {!showStat ? null : <span className="text-neutral-600">{stat}</span>}
        </button>
        {(card.name === "write" || card.name === "edit") && diff !== undefined ? (
          <button
            type="button"
            data-testid="tool-view-changes"
            className="shrink-0 rounded border border-neutral-700 px-2 py-0.5 text-neutral-500 hover:text-neutral-300"
            onClick={() => {
              setDiffSelection(diff.path);
              openRightRail("changes");
            }}
          >
            查看变更
          </button>
        ) : null}
        <button
          type="button"
          data-testid="tool-details"
          className="shrink-0 rounded border border-neutral-700 px-2 py-0.5 text-neutral-500 hover:text-neutral-300"
          onClick={() => selectTool(card.callId)}
        >
          详情
        </button>
      </div>
      {expanded ? (
        <div id={`tool-body-${seq}`} className="space-y-2 border-t border-neutral-800 px-3 py-2">
          {card.approval === "UNAVAILABLE" ? (
            <p data-testid="approval-timeout-hint" className="text-amber-300">
              审批已超时，工具被拒。可再次发消息让模型重试。
            </p>
          ) : null}
          {diff === undefined ? null : (
            <div data-testid="tool-diff">
              <p className="text-neutral-500">
                变更 {diff.path}（+{diff.added} −{diff.removed}）
              </p>
              {diff.before === null ? (
                <p data-testid="tool-diff-no-baseline" className="text-neutral-500">
                  没有读取基线，无法比较
                </p>
              ) : null}
              <pre className="max-h-40 overflow-auto font-mono text-neutral-300">
                {diff.rows
                  .slice(0, 60)
                  .map((row) => `${row.type === "add" ? "+" : row.type === "del" ? "−" : " "}${row.text}`)
                  .join("\n")}
              </pre>
            </div>
          )}
          <div>
            <p className="text-neutral-500">参数</p>
            <pre className="max-h-40 overflow-auto whitespace-pre-wrap text-neutral-300">
              {JSON.stringify(card.args, null, 2)}
            </pre>
          </div>
          <div>
            <p className="text-neutral-500">结果</p>
            <pre className="max-h-40 overflow-auto whitespace-pre-wrap text-neutral-300">
              {card.resultText ?? (card.status === "running" ? "运行中…" : "（无内容）")}
            </pre>
          </div>
        </div>
      ) : null}
    </div>
  );
}
