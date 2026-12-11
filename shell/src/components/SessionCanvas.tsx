import { Fragment, useEffect, useMemo, useState } from "react";
import { deriveFileChanges } from "../core/files";
import { deriveFences } from "../core/fences";
import { deriveGoal } from "../core/goals";
import { derivePhase } from "../core/phases";
import { groupCanvas, metaOf, titleOf, type TurnGroupRow } from "../core/groups";
import { visibleCanvas } from "../core/transcript";
import { useAppStore } from "../stores/app";
import ArtifactCard from "./ArtifactCard";
import CompactionRow from "./CompactionRow";
import ContextBanner from "./ContextBanner";
import EventTimeline from "./EventTimeline";
import FenceCard from "./FenceCard";
import GoalBanner from "./GoalBanner";
import MemoryBadge from "./MemoryBadge";
import MessageText from "./MessageText";
import ReasoningRow from "./ReasoningRow";
import StatusRow from "./StatusRow";
import SubagentDirectory from "./SubagentDirectory";
import ToolRow from "./ToolRow";
import TrajectoryView from "./TrajectoryView";
import TurnRoundDivider from "./TurnRoundDivider";

type CanvasTab = "conversation" | "events" | "trajectory";

function endLabel(reason: string | null, code: string | null): string {
  switch (reason) {
    case "session_ended":
      return "会话已结束";
    case "slow_consumer":
      return "服务器因消费过慢断开";
    case "history_complete":
      return "回放完成";
    case "error":
      return code === null ? "连接终止" : `连接终止（${code}）`;
    default:
      return "连接已终止";
  }
}

interface TurnGroupBarProps {
  view: TurnGroupRow;
  open: boolean;
  nowMs: number;
  onToggle: () => void;
}

/** 轮尾父行：该轮最后一条，运行中即状态行；折叠时只显示标题与元信息。 */
function TurnGroupBar({ view, open, nowMs, onToggle }: TurnGroupBarProps) {
  return (
    <div
      data-testid="turn-group"
      data-turn={view.turn}
      data-running={view.running}
      data-open={open}
    >
      <div
        data-testid="turn-group-surface"
        className="group/row relative flex min-h-8 items-center rounded-md px-2 hover:bg-surface-hover"
      >
        <button
          type="button"
          aria-expanded={open}
          aria-label={open ? "收起本轮过程" : "展开本轮过程"}
          onClick={onToggle}
          className="absolute inset-0 rounded-md"
        />
        <span
          data-testid="turn-group-summary"
          className="pointer-events-none flex min-w-0 flex-1 items-center gap-2 py-1 text-sm text-fg-muted group-hover/row:text-fg-secondary"
        >
          <span data-testid="turn-group-title">{titleOf(view, view.liveCategory)}</span>
          <span data-testid="turn-group-meta" className="text-xs tabular-nums text-fg-muted">
            {metaOf(view, nowMs)}
          </span>
        </span>
        <svg
          aria-hidden="true"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className={`pointer-events-none size-3 shrink-0 text-fg-muted transition-transform duration-150 motion-reduce:transition-none ${
            open ? "rotate-90" : ""
          }`}
        >
          <path d="M6 3l5 5-5 5" />
        </svg>
      </div>
    </div>
  );
}

export default function SessionCanvas() {
  const sessionId = useAppStore((state) => state.currentSessionId);
  const sessions = useAppStore((state) => state.sessions);
  const projection = useAppStore((state) => state.projection);
  const baseline = useAppStore((state) => state.baseline);
  const connection = useAppStore((state) => state.connection);
  const pending = useAppStore((state) => state.pending);
  const nowMs = useAppStore((state) => state.nowMs);
  const openRightRail = useAppStore((state) => state.openRightRail);
  const setActiveFile = useAppStore((state) => state.setActiveFile);
  const commandResults = useAppStore((state) => state.commandResults);
  const replay = useAppStore((state) => state.replay);
  const startReplay = useAppStore((state) => state.startReplay);
  const stopReplay = useAppStore((state) => state.stopReplay);
  const setReplaySpeed = useAppStore((state) => state.setReplaySpeed);
  const selectTool = useAppStore((state) => state.selectTool);
  const showCodes = useAppStore((state) => state.settings.display.showCodes);
  const shownRecords = replay.active
    ? projection.records.filter((record) => record.seq <= (replay.cursor ?? -1))
    : projection.records;
  const view = visibleCanvas({ ...projection, records: shownRecords }, baseline);
  const [openTurns, setOpenTurns] = useState<ReadonlySet<number>>(() => new Set<number>());
  const entries = groupCanvas(view.rows, openTurns);
  const toggleTurn = (turn: number) => {
    setOpenTurns((current) => {
      const next = new Set(current);
      if (next.has(turn)) next.delete(turn);
      else next.add(turn);
      return next;
    });
  };
  const changes = useMemo(() => deriveFileChanges(projection.records), [projection.records]);
  const fences = useMemo(() => deriveFences(projection.records), [projection.records]);
  const goal = useMemo(() => deriveGoal(projection.records), [projection.records]);
  const fencesByCall = new Map<string, typeof fences>();
  const orphanFences: typeof fences = [];
  for (const fence of fences) {
    if (fence.callId === null) {
      orphanFences.push(fence);
      continue;
    }
    const bucket = fencesByCall.get(fence.callId) ?? [];
    bucket.push(fence);
    fencesByCall.set(fence.callId, bucket);
  }
  const openFile = (path: string, line: number | null) => {
    setActiveFile({ path, line });
    openRightRail("file");
  };
  const knownCallIds = new Set(
    projection.records.flatMap((record) =>
      record.type === "tool/call" && typeof record.payload.tool_call_id === "string"
        ? [record.payload.tool_call_id]
        : [],
    ),
  );
  // 只有「没有配对的工具卡」才算游离围栏；被轮折叠收起的过程行不是游离。
  const detachedFences = fences.filter(
    (fence) => fence.callId === null || !knownCallIds.has(fence.callId),
  );
  const decidedApprovals = useAppStore((state) => state.decidedApprovals);
  const phase = derivePhase(projection.records, decidedApprovals);
  const phaseRecord =
    phase?.seq === null || phase?.seq === undefined
      ? undefined
      : projection.records.find((record) => record.seq === phase.seq);
  const sinceMs = phaseRecord === undefined ? null : Date.parse(phaseRecord.ts);
  const session = sessions.find((item) => item.session_id === sessionId);
  const title = session?.title;
  const sessionStatus = session?.status;
  const [tab, setTab] = useState<CanvasTab>("conversation");
  const [focusSeq, setFocusSeq] = useState<number | null>(null);

  const jumpToEvent = (seq: number) => {
    setFocusSeq(seq);
    setTab("events");
  };

  useEffect(() => {
    return () => {
      useAppStore.getState().stopReplay();
    };
  }, []);

  useEffect(() => {
    if (tab !== "trajectory" && replay.active) stopReplay();
  }, [tab, replay.active, stopReplay]);

  useEffect(() => {
    setOpenTurns(new Set<number>());
  }, [sessionId]);

  return (
    <div data-testid="session-canvas" data-session-id={sessionId ?? ""} className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <p data-testid="canvas-current" className="truncate text-xs text-neutral-600">
            会话 {title || sessionId}
          </p>
          {sessionStatus === "ended" ? (
            <span
              data-testid="readonly-badge"
              className="shrink-0 rounded border border-neutral-700 px-1 text-xs text-neutral-400"
            >
              只读回放
            </span>
          ) : null}
        </div>
        <div className="flex items-center gap-2">
          <MemoryBadge records={shownRecords} />
          <SubagentDirectory />
        </div>
      </div>

      {connection.status === "reconnecting" ? (
        <p data-testid="connection-reconnecting" className="text-xs text-amber-400">
          连接中断，正在恢复…
        </p>
      ) : null}

      {connection.status === "ended" ? (
        <p
          data-testid="stream-end"
          data-reason={connection.endReason ?? ""}
          className="text-xs text-neutral-400"
        >
          {endLabel(connection.endReason, connection.endCode)}
        </p>
      ) : null}

      {view.source === "snapshot" ? (
        <p data-testid="canvas-baseline" className="text-xs text-neutral-500">
          正在同步…（已显示快照基线）
        </p>
      ) : null}

      <div role="tablist" className="flex gap-1 border-b border-neutral-800 pb-1">
        <button
          data-testid="view-conversation"
          data-active={tab === "conversation"}
          type="button"
          className={`rounded px-2 py-1 text-xs ${
            tab === "conversation" ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
          }`}
          onClick={() => setTab("conversation")}
        >
          对话
        </button>
        <button
          data-testid="view-events"
          data-active={tab === "events"}
          type="button"
          className={`rounded px-2 py-1 text-xs ${
            tab === "events" ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
          }`}
          onClick={() => setTab("events")}
        >
          事件
        </button>
        <button
          data-testid="view-trajectory"
          data-active={tab === "trajectory"}
          type="button"
          className={`rounded px-2 py-1 text-xs ${
            tab === "trajectory" ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
          }`}
          onClick={() => setTab("trajectory")}
        >
          轨迹
        </button>
      </div>

      {tab === "events" ? (
        <EventTimeline records={projection.records} focusSeq={focusSeq} />
      ) : null}

      {tab === "trajectory" ? (
        <>
          <div
            data-testid="replay-controls"
            className="flex flex-wrap items-center gap-2 text-xs text-neutral-500"
          >
            {replay.active ? (
              <button
                data-testid="replay-stop"
                type="button"
                className="rounded border border-neutral-700 px-2 py-0.5 text-neutral-300"
                onClick={() => stopReplay()}
              >
                停止
              </button>
            ) : (
              <button
                data-testid="replay-start"
                type="button"
                className="rounded border border-neutral-700 px-2 py-0.5 text-neutral-300 disabled:opacity-40"
                disabled={projection.records.length === 0}
                onClick={() => startReplay()}
              >
                重放
              </button>
            )}
            {([1, 2, 4] as const).map((speed) => (
              <button
                key={speed}
                data-testid={`replay-speed-${speed}`}
                data-active={replay.speed === speed}
                type="button"
                className={`rounded px-2 py-0.5 ${
                  replay.speed === speed ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
                }`}
                onClick={() => setReplaySpeed(speed)}
              >
                {speed}x
              </button>
            ))}
            {replay.active ? (
              <span data-testid="replay-cursor">重放中 · seq {replay.cursor}</span>
            ) : null}
          </div>
          <TrajectoryView records={projection.records} onSelectTool={selectTool} />
        </>
      ) : null}

      {tab === "conversation" && view.foldedTurns > 0 ? (
        <p data-testid="folded-summary" className="text-xs text-neutral-600">
          更早的 {view.foldedTurns} 轮已折叠
        </p>
      ) : null}

      {tab === "conversation"
        ? entries.map((entry, index) => {
            if (entry.kind === "group-footer") {
              return (
                <TurnGroupBar
                  key={`turn-group-${entry.view.seq}`}
                  view={entry.view}
                  open={entry.open}
                  nowMs={nowMs}
                  onToggle={() => toggleTurn(entry.view.turn)}
                />
              );
            }
            const row = entry.row;
            return row.kind === "error" ? (
              <div
                key={`error-${row.seq}`}
                data-testid="error-row"
                data-code={row.code}
                className="rounded border border-red-900 bg-red-950/40 px-3 py-2 text-xs text-red-300"
              >
                {row.code}
                {row.text === "" ? null : `：${row.text}`}
              </div>
            ) : row.kind === "reasoning" ? (
              <ReasoningRow key={`reasoning-${row.seq}`} text={row.text} running={row.running} seq={row.seq} />
            ) : row.kind === "tool" ? (
              <Fragment key={`tool-${row.seq}`}>
                <ToolRow card={row.card} diff={changes.byCall.get(row.card.callId)} />
                {(fencesByCall.get(row.card.callId) ?? []).map((fence) => (
                  <FenceCard key={`fence-${fence.seq}`} fence={fence} showCode={showCodes} />
                ))}
              </Fragment>
            ) : row.kind === "goal-round" ? (
              <TurnRoundDivider key={`goal-round-${row.seq}`} round={row.round} cap={row.cap} />
            ) : row.kind === "artifact" ? (
              <ArtifactCard key={`artifact-${row.seq}`} path={row.path} title={row.title} />
            ) : row.kind === "attempt" ? (
              <div
                key={`attempt-${row.seq}`}
                data-testid="attempt-row"
                data-seq={row.seq}
                className="whitespace-pre-wrap px-3 py-2 text-xs text-amber-300"
              >
                <span className="text-amber-500">这次尝试被打断（部分内容）</span>
                <div className="mt-1">{row.text}</div>
              </div>
            ) : row.kind === "retry" ? (
              <div
                key={`retry-${row.seq}`}
                data-testid="retry-row"
                data-attempt={row.attempt}
                className="px-3 py-2 text-xs text-fg-muted"
              >
                已重试（第 {row.attempt} 次）
              </div>
            ) : row.kind === "compaction" ? (
              <CompactionRow key={`compaction-${row.seq}`} row={row} />
            ) : row.kind === "context-error" ? (
              <ContextBanner key={`context-error-${row.seq}`} code={row.code} detail={row.detail} />
            ) : row.kind === "turn-group" ? null : (
              <div
                key={`message-${row.seq ?? index}`}
                data-testid={view.source === "snapshot" ? "baseline-message" : "message-row"}
                data-role={row.role}
                data-seq={row.seq ?? ""}
                className={`whitespace-pre-wrap text-sm ${
                  row.role === "user"
                    ? "rounded-md bg-surface-raised px-3 py-2 text-fg"
                    : "text-fg"
                }`}
              >
                {view.source === "snapshot" ? row.text : <MessageText text={row.text} onOpenFile={openFile} />}
                {row.interrupted ? (
                  <span className="pl-2 text-xs text-amber-400">（被打断）</span>
                ) : null}
                {row.seq === null ? null : (
                  <button
                    data-testid="message-source"
                    data-seq={row.seq}
                    type="button"
                    className="ml-2 inline-flex min-h-6 items-center rounded px-2 text-xs text-fg-muted hover:bg-surface-hover hover:text-fg"
                    onClick={() => {
                      if (row.seq !== null) jumpToEvent(row.seq);
                    }}
                  >
                    来源
                  </button>
                )}
              </div>
            );
          })
        : null}

      {tab === "conversation"
        ? detachedFences.map((fence) => (
            <FenceCard key={`fence-${fence.seq}`} fence={fence} showCode={showCodes} />
          ))
        : null}

      {tab === "conversation" && goal !== null ? <GoalBanner goal={goal} /> : null}

      {tab === "conversation"
        ? commandResults.map((result) => (
            <div
              key={`command-${result.id}`}
              data-testid="command-result"
              data-name={result.name}
              data-ok={result.ok}
              className="whitespace-pre-wrap px-3 py-2 text-xs text-fg-muted"
            >
              <span>/{result.name}</span>
              <div className="mt-1">{result.output}</div>
            </div>
          ))
        : null}

      {tab === "conversation" && phase !== null ? (
        <StatusRow view={phase} sinceMs={sinceMs} nowMs={nowMs} />
      ) : null}

      {tab === "conversation"
        ? pending.map((message) => (
            <div
              key={`pending-${message.id}`}
              data-testid="pending-message"
              data-queued={message.queued}
              className="flex items-center gap-2 rounded bg-neutral-900 px-3 py-2 text-sm text-neutral-200"
            >
              <span>{message.content}</span>
              {message.queued ? (
                <span data-testid="pending-queued" className="text-xs text-amber-400">
                  已排队
                </span>
              ) : null}
            </div>
          ))
        : null}
    </div>
  );
}
