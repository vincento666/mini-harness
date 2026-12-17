import { useState } from "react";
import type { FileDiff } from "../core/files";
import { categoryOf, closedLabel } from "../core/groups";
import { toolPhase } from "../core/phases";
import type { ToolCard } from "../core/tools";
import { useAppStore } from "../stores/app";
import Icon, { type IconName } from "./icons";
import ProcessRow from "./ProcessRow";

const ICONS: Record<ToolCard["intent"], IconName> = {
  terminal: "terminal",
  read: "file",
  diff: "edit",
  search: "search",
  generic: "gear",
};

const COLORS: Record<ToolCard["status"], string> = {
  running: "",
  ok: "",
  failed: "text-red-300",
  cancelled: "text-amber-300",
};

const ACTION =
  "inline-flex min-h-6 items-center rounded px-2 text-xs text-fg-muted hover:bg-surface-hover hover:text-fg";

interface ToolRowProps {
  card: ToolCard;
  diff?: FileDiff;
  /** 是否是最新正在执行的动作行：只有它带流光，其余运行中行保持静止。 */
  live?: boolean;
}

/**
 * 工具子行标题：运行中「相位词 · 工具名 · 参数首行」，定稿「结束态标签 · 工具名」。
 * 参数原文留在展开体；`data-name` 恒为工具名，不当标题用。流光只落在相位词上，
 * 后面的命令内容不跟着扫光。
 */
export default function ToolRow({ card, diff, live }: ToolRowProps) {
  const [expanded, setExpanded] = useState(false);
  const selectTool = useAppStore((state) => state.selectTool);
  const openRightRail = useAppStore((state) => state.openRightRail);
  const setDiffSelection = useAppStore((state) => state.setDiffSelection);
  const stat = diff === undefined ? card.stat : `+${diff.added} −${diff.removed}`;
  const showStat = stat !== null && stat !== "+0 −0";
  const running = card.status === "running";
  const shimmer = live ?? running;
  const phase = toolPhase(card);
  const detail = phase.detail ?? card.detail;
  const titleClass = running ? "" : COLORS[card.status] || "text-fg-muted";

  return (
    <ProcessRow
      testId="tool-row"
      data={{
        name: card.name,
        status: card.status,
        "call-id": card.callId,
        subagent: card.name === "subagent",
      }}
      icon={<Icon name={ICONS[card.intent]} size={16} />}
      iconKind="tool"
      live={shimmer}
      sweepIcon={shimmer}
      summary={
        <span data-testid="tool-row-title" className={titleClass}>
          {running ? (
            <>
              <span className={shimmer ? "status-shimmer" : undefined}>{phase.text}</span>
              {` · ${card.name}`}
              {detail === null ? null : ` · ${detail}`}
            </>
          ) : (
            `${closedLabel(categoryOf(card.name))} · ${card.name}`
          )}
        </span>
      }
      meta={showStat ? <span className="shrink-0">{stat}</span> : undefined}
      actions={
        <>
          {(card.name === "write" || card.name === "edit") && diff !== undefined ? (
            <button
              type="button"
              data-testid="tool-view-changes"
              className={ACTION}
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
            className={ACTION}
            onClick={() => selectTool(card.callId)}
          >
            详情
          </button>
        </>
      }
      toggleLabel={expanded ? "收起工具详情" : "展开工具详情"}
      expanded={expanded}
      onToggle={() => setExpanded((value) => !value)}
    >
      <div className="space-y-2 text-xs">
        {card.approval === "UNAVAILABLE" ? (
          <p data-testid="approval-timeout-hint" className="text-amber-300">
            审批已超时，工具被拒。可再次发消息让模型重试。
          </p>
        ) : null}
        {diff === undefined ? null : (
          <div data-testid="tool-diff">
            <p className="text-fg-muted">
              变更 {diff.path}（+{diff.added} −{diff.removed}）
            </p>
            {diff.before === null ? (
              <p data-testid="tool-diff-no-baseline" className="text-fg-muted">
                没有读取基线，无法比较
              </p>
            ) : null}
            <pre className="max-h-40 overflow-auto font-mono text-fg-secondary">
              {diff.rows
                .slice(0, 60)
                .map((row) => `${row.type === "add" ? "+" : row.type === "del" ? "−" : " "}${row.text}`)
                .join("\n")}
            </pre>
          </div>
        )}
        <div>
          <p className="text-fg-muted">参数</p>
          <pre className="max-h-40 overflow-auto whitespace-pre-wrap text-fg-secondary">
            {JSON.stringify(card.args, null, 2)}
          </pre>
        </div>
        <div>
          <p className="text-fg-muted">结果</p>
          <pre className="max-h-40 overflow-auto whitespace-pre-wrap text-fg-secondary">
            {card.resultText ?? (card.status === "running" ? "运行中…" : "（无内容）")}
          </pre>
        </div>
      </div>
    </ProcessRow>
  );
}
