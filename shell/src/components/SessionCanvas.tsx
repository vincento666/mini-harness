import { Fragment, useEffect, useMemo, useState } from "react";
import { deriveFileChanges } from "../core/files";
import { deriveFences } from "../core/fences";
import { deriveGoal } from "../core/goals";
import { derivePhase } from "../core/phases";
import { visibleCanvas, type TranscriptRow } from "../core/transcript";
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

type TaskSummary = Extract<TranscriptRow, { kind: "task-summary" }>;

interface TaskSummaryRowProps {
  row: TaskSummary;
  nowMs: number;
  /** 自动折叠关闭时任务头只是统计条，不承担收起/展开。 */
  collapsible: boolean;
  expanded: boolean;
  onToggle: () => void;
}

/** 任务头：整个会话一个，永远在最前；收起的是全部过程行，消息与回答不受影响。 */
function TaskSummaryRow({ row, nowMs, collapsible, expanded, onToggle }: TaskSummaryRowProps) {
  const elapsed =
    row.startedAt === null
      ? null
      : Math.max(0, Math.floor((nowMs - Date.parse(row.startedAt)) / 1000));
  const label = row.running ? "进行中" : "已完成";
  const timing = row.running
    ? elapsed === null
      ? null
      : `${elapsed}s…`
    : row.durationS === null
      ? null
      : `用时 ${row.durationS}s`;
  const stats = [
    row.stats.editedFiles > 0 ? `已编辑 ${row.stats.editedFiles} 个文件` : null,
    row.stats.readFiles > 0 ? `已读取 ${row.stats.readFiles} 个文件` : null,
    row.stats.commands > 0 ? `已执行 ${row.stats.commands} 条命令` : null,
  ]
    .filter((item): item is string => item !== null)
    .join(" · ");
  const className =
    "flex w-full flex-wrap items-center gap-x-2 rounded border border-neutral-800 px-3 py-2 text-left text-xs text-neutral-500";
  const body = (
    <>
      {collapsible ? <span aria-hidden="true">{expanded ? "▾" : "▸"}</span> : null}
      <span>{label}</span>
      {timing === null ? null : <span>· {timing}</span>}
      <span>· {row.steps} 步</span>
      <span>· {row.toolCalls} 次工具调用</span>
      {stats === "" ? null : <span className="w-full text-neutral-600">{stats}</span>}
    </>
  );

  if (!collapsible) {
    return (
      <div data-testid="task-summary" data-running={row.running} className={className}>
        {body}
      </div>
    );
  }
  return (
    <button
      type="button"
      data-testid="task-summary"
      data-running={row.running}
      data-expanded={expanded}
      aria-expanded={expanded}
      onClick={onToggle}
      className={`${className} hover:text-neutral-300`}
    >
      {body}
    </button>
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
  const taskExpanded = useAppStore((state) => state.taskExpanded);
  const toggleTask = useAppStore((state) => state.toggleTask);
  const openRightRail = useAppStore((state) => state.openRightRail);
  const setActiveFile = useAppStore((state) => state.setActiveFile);
  const commandResults = useAppStore((state) => state.commandResults);
  const replay = useAppStore((state) => state.replay);
  const startReplay = useAppStore((state) => state.startReplay);
  const stopReplay = useAppStore((state) => state.stopReplay);
  const setReplaySpeed = useAppStore((state) => state.setReplaySpeed);
  const selectTool = useAppStore((state) => state.selectTool);
  const autoCollapse = useAppStore((state) => state.settings.display.autoCollapse);
  const showCodes = useAppStore((state) => state.settings.display.showCodes);
  const shownRecords = replay.active
    ? projection.records.filter((record) => record.seq <= (replay.cursor ?? -1))
    : projection.records;
  const fold = autoCollapse && !taskExpanded;
  const view = visibleCanvas({ ...projection, records: shownRecords }, baseline, fold);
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
  // 只有「没有配对的工具卡」才算游离围栏；被任务头收起的过程行不是游离。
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
  const title = sessions.find((session) => session.session_id === sessionId)?.title;
  const sessionStatus = sessions.find((session) => session.session_id === sessionId)?.status;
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
        ? view.rows.map((row, index) =>
            row.kind === "error" ? (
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
                <ToolRow card={row.card} seq={row.seq} diff={changes.byCall.get(row.card.callId)} />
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
                className="whitespace-pre-wrap rounded border border-amber-900 bg-amber-950/20 px-3 py-2 text-xs text-amber-300"
              >
                <span className="text-amber-500">这次尝试被打断（部分内容）</span>
                <div className="mt-1">{row.text}</div>
              </div>
            ) : row.kind === "task-summary" ? (
              <TaskSummaryRow
                key={`task-summary-${row.seq}`}
                row={row}
                nowMs={nowMs}
                collapsible={autoCollapse}
                expanded={taskExpanded || !autoCollapse}
                onToggle={toggleTask}
              />
            ) : row.kind === "retry" ? (
              <div
                key={`retry-${row.seq}`}
                data-testid="retry-row"
                data-attempt={row.attempt}
                className="rounded border border-neutral-800 px-3 py-2 text-xs text-neutral-500"
              >
                已重试（第 {row.attempt} 次）
              </div>
            ) : row.kind === "turn" ? (
              <div
                key={`turn-${row.seq}`}
                data-testid="turn-row"
                data-turn={row.turn}
                data-seq={row.seq}
                className="border-t border-neutral-800 pt-2 text-xs text-neutral-500"
              >
                轮 {row.turn}
              </div>
            ) : row.kind === "compaction" ? (
              <CompactionRow key={`compaction-${row.seq}`} row={row} />
            ) : row.kind === "context-error" ? (
              <ContextBanner key={`context-error-${row.seq}`} code={row.code} detail={row.detail} />
            ) : (
              <div
                key={`message-${row.seq ?? index}`}
                data-testid={view.source === "snapshot" ? "baseline-message" : "message-row"}
                data-role={row.role}
                data-seq={row.seq ?? ""}
                className={`whitespace-pre-wrap rounded px-3 py-2 text-sm ${
                  row.role === "user"
                    ? "bg-neutral-900 text-neutral-200"
                    : "bg-neutral-800/60 text-neutral-100"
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
                    className="ml-2 text-xs text-neutral-500 hover:text-neutral-300"
                    onClick={() => {
                      if (row.seq !== null) jumpToEvent(row.seq);
                    }}
                  >
                    来源
                  </button>
                )}
              </div>
            ),
          )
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
              className="whitespace-pre-wrap rounded border border-neutral-800 px-3 py-2 text-xs text-neutral-300"
            >
              <span className="text-neutral-500">/{result.name}</span>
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
