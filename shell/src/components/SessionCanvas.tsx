import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { deriveFileChanges } from "../core/files";
import { deriveFences } from "../core/fences";
import { deriveGoal } from "../core/goals";
import {
  COLLAPSE_GRACE_MS,
  collapseAction,
  deriveInteractions,
  segmentInteractions,
  type InteractionView,
} from "../core/interactions";
import { derivePhase } from "../core/phases";
import { groupCanvas, stepKeyOf, type CanvasEntry, type StepGroupRow } from "../core/groups";
import { visibleCanvas, type TranscriptRow } from "../core/transcript";
import { useAppStore } from "../stores/app";
import ArtifactCard from "./ArtifactCard";
import CompactionRow from "./CompactionRow";
import ContextBanner from "./ContextBanner";
import EventTimeline from "./EventTimeline";
import FenceCard from "./FenceCard";
import GoalBanner from "./GoalBanner";
import InteractionGroup from "./InteractionGroup";
import MarkdownText from "./MarkdownText";
import MemoryBadge from "./MemoryBadge";
import MessageActions from "./MessageActions";
import ReasoningRow from "./ReasoningRow";
import SessionHeader from "./SessionHeader";
import StepGroup from "./StepGroup";
import SubagentDirectory from "./SubagentDirectory";
import ToolRow from "./ToolRow";
import TrajectoryView from "./TrajectoryView";
import TurnGroup from "./TurnGroup";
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
  const interactions = useMemo(
    () => (view.source === "projection" ? deriveInteractions(shownRecords) : []),
    [view.source, shownRecords],
  );
  const [openTurns, setOpenTurns] = useState<ReadonlySet<number>>(() => new Set<number>());
  // 步骤折叠态：没记过就按默认走（正在执行的那一步展开），记过就是用户手动开合过。
  const [openSteps, setOpenSteps] = useState<ReadonlyMap<string, boolean>>(
    () => new Map<string, boolean>(),
  );
  // 总标题的展开态：没记过就按默认走（进行中展开、结束态收起），记过就是用户手动开合过。
  const [openInteractions, setOpenInteractions] = useState<ReadonlyMap<number, boolean>>(
    () => new Map<number, boolean>(),
  );
  const goal = useMemo(() => deriveGoal(projection.records), [projection.records]);
  const wasRunning = useRef<Map<number, boolean>>(new Map());
  const collapseTimers = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map());
  // 用户手动开合过的交互：自动折叠不再覆盖它，折叠状态在会话内保持。
  const manualInteractions = useRef<Set<number>>(new Set());
  useEffect(() => {
    const previous = wasRunning.current;
    const next = new Map<number, boolean>();
    const opened: number[] = [];
    const kept: number[] = [];
    const collapsed: number[] = [];
    for (const item of interactions) {
      next.set(item.index, item.running);
      const pending = collapseTimers.current.get(item.index);
      const action = collapseAction(
        previous.get(item.index),
        item.running,
        pending !== undefined,
        goal?.phase === "complete",
      );
      if (action === "open") {
        if (pending !== undefined) clearTimeout(pending);
        collapseTimers.current.delete(item.index);
        opened.push(item.index);
      } else if (action === "defer") {
        // 收口不当场折叠：先保持展开，500ms 后（或目标完成）再收起。
        kept.push(item.index);
        const handle = setTimeout(() => {
          collapseTimers.current.delete(item.index);
          if (manualInteractions.current.has(item.index)) return;
          setOpenInteractions((current) => {
            const updated = new Map(current);
            updated.set(item.index, false);
            return updated;
          });
        }, COLLAPSE_GRACE_MS);
        collapseTimers.current.set(item.index, handle);
      } else if (action === "collapse") {
        collapsed.push(item.index);
      }
    }
    wasRunning.current = next;
    if (opened.length === 0 && kept.length === 0 && collapsed.length === 0) return;
    setOpenInteractions((current) => {
      const updated = new Map(current);
      for (const index of opened) updated.delete(index);
      // 手动收起过的不被 grace 重新撑开。
      for (const index of kept) if (!updated.has(index)) updated.set(index, true);
      for (const index of collapsed) updated.set(index, false);
      return updated;
    });
  }, [interactions, goal]);
  useEffect(() => {
    const timers = collapseTimers.current;
    return () => {
      for (const handle of timers.values()) clearTimeout(handle);
      timers.clear();
    };
  }, []);
  const interactionOpen = (item: InteractionView): boolean =>
    openInteractions.get(item.index) ?? item.running;
  const toggleInteraction = (item: InteractionView) => {
    manualInteractions.current.add(item.index);
    setOpenInteractions((current) => {
      const next = new Map(current);
      next.set(item.index, !(current.get(item.index) ?? item.running));
      return next;
    });
  };
  const entries = groupCanvas(view.rows, openTurns, openSteps);
  // 子行与步骤标题由各自的父容器渲染，不进交互分段。
  const segments = segmentInteractions(
    entries.filter(
      (entry) =>
        entry.kind !== "group-child" &&
        entry.kind !== "step-child" &&
        entry.kind !== "step-footer",
    ),
    interactions,
  );
  const toggleTurn = (turn: number) => {
    setOpenTurns((current) => {
      const next = new Set(current);
      if (next.has(turn)) next.delete(turn);
      else next.add(turn);
      return next;
    });
  };
  const toggleStep = (row: StepGroupRow) => {
    setOpenSteps((current) => {
      const key = stepKeyOf(row);
      const next = new Map(current);
      next.set(key, !(current.get(key) ?? row.running));
      return next;
    });
  };
  const changes = useMemo(() => deriveFileChanges(projection.records), [projection.records]);
  const fences = useMemo(() => deriveFences(projection.records), [projection.records]);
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
  const session = sessions.find((item) => item.session_id === sessionId);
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

  const lastSessionId = useRef<string | null>(sessionId);
  useEffect(() => {
    // 只在真的换会话时清：首帧的 effect 顺序会把 wasRunning 抹掉，害得收口当不成 defer。
    if (lastSessionId.current === sessionId) return;
    lastSessionId.current = sessionId;
    setOpenTurns(new Set<number>());
    setOpenSteps(new Map<string, boolean>());
    setOpenInteractions(new Map<number, boolean>());
    wasRunning.current = new Map();
    manualInteractions.current = new Set();
    for (const handle of collapseTimers.current.values()) clearTimeout(handle);
    collapseTimers.current.clear();
  }, [sessionId]);

  const renderRow = (row: TranscriptRow, index: number, live = false): ReactNode =>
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
      <ReasoningRow
        key={`reasoning-${row.seq}`}
        text={row.text}
        running={row.running}
        seq={row.seq}
        nowMs={nowMs}
        live={live}
      />
    ) : row.kind === "tool" ? (
      <Fragment key={`tool-${row.seq}`}>
        <ToolRow card={row.card} diff={changes.byCall.get(row.card.callId)} live={live} />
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
    ) : row.kind === "turn-group" || row.kind === "step-group" ? null : (
      <div
        key={`message-${row.seq ?? index}`}
        data-testid={view.source === "snapshot" ? "baseline-message" : "message-row"}
        data-role={row.role}
        data-seq={row.seq ?? ""}
        className={`msg-row ${row.role}`}
      >
        {row.role === "user" ? (
          <div className="bubble">
            <MarkdownText text={row.text} onOpenFile={openFile} />
            {row.interrupted ? (
              <span className="pl-2 text-xs text-amber-400">（被打断）</span>
            ) : null}
          </div>
        ) : (
          <div className="msg-body">
            <MarkdownText text={row.text} onOpenFile={openFile} />
            {row.interrupted ? (
              <span className="pl-2 text-xs text-amber-400">（被打断）</span>
            ) : null}
          </div>
        )}
        <MessageActions text={row.text} seq={row.seq} onJump={jumpToEvent} />
      </div>
    );

  // 每轮只有最新一个仍在执行的动作行带流光：更早的行保持静止。
  const liveSeqByTurn = new Map<number, number>();
  for (const entry of entries) {
    if (entry.kind !== "group-child" && entry.kind !== "step-child") continue;
    const row = entry.row;
    const active =
      (row.kind === "reasoning" && row.running) ||
      (row.kind === "tool" && row.card.status === "running");
    if (active) liveSeqByTurn.set(entry.turn, row.seq);
  }
  // 步骤的子行先按 (轮, 步) 收集：步骤标题排在它那一步的动作行之前。
  const stepChildren = new Map<string, ReactNode[]>();
  for (const entry of entries) {
    if (entry.kind !== "step-child") continue;
    const key = `${entry.turn}:${entry.step}`;
    const bucket = stepChildren.get(key) ?? [];
    bucket.push(renderRow(entry.row, 0, liveSeqByTurn.get(entry.turn) === entry.row.seq));
    stepChildren.set(key, bucket);
  }
  // 轮的子行按条目顺序收集：步骤块与轮级行（消息、工件）保持时间顺序。
  const childrenByTurn = new Map<number, ReactNode[]>();
  for (const entry of entries) {
    if (entry.kind === "group-child") {
      const bucket = childrenByTurn.get(entry.turn) ?? [];
      bucket.push(renderRow(entry.row, 0, liveSeqByTurn.get(entry.turn) === entry.row.seq));
      childrenByTurn.set(entry.turn, bucket);
    } else if (entry.kind === "step-footer") {
      const bucket = childrenByTurn.get(entry.turn) ?? [];
      bucket.push(
        <StepGroup
          key={`step-group-${entry.view.seq}`}
          view={entry.view}
          open={entry.open}
          onToggle={() => toggleStep(entry.view)}
        >
          {stepChildren.get(`${entry.turn}:${entry.view.step}`) ?? null}
        </StepGroup>,
      );
      childrenByTurn.set(entry.turn, bucket);
    }
  }
  // step 收起时只留正在跑的那一行：按轮取最新一个未完成动作。
  const previewByTurn = new Map<number, TranscriptRow>();
  let previewTurn: number | null = null;
  for (const row of view.rows) {
    if (row.kind === "turn-group") {
      previewTurn = row.turn;
      continue;
    }
    if (previewTurn === null) continue;
    const active =
      (row.kind === "reasoning" && row.running) ||
      (row.kind === "tool" && row.card.status === "running");
    if (active) previewByTurn.set(previewTurn, row);
  }

  const nodes = new Map<CanvasEntry, ReactNode>();
  entries.forEach((entry, index) => {
    if (
      entry.kind === "group-child" ||
      entry.kind === "step-child" ||
      entry.kind === "step-footer"
    ) {
      return;
    }
    if (entry.kind === "group-footer") {
      const preview = entry.open ? undefined : previewByTurn.get(entry.view.turn);
      nodes.set(
        entry,
        <TurnGroup
          key={`turn-group-${entry.view.seq}`}
          view={entry.view}
          open={entry.open}
          phase={phase}
          nowMs={nowMs}
          preview={preview === undefined ? undefined : renderRow(preview, index, true)}
          onToggle={() => toggleTurn(entry.view.turn)}
        >
          {childrenByTurn.get(entry.view.turn) ?? null}
        </TurnGroup>,
      );
      return;
    }
    nodes.set(entry, renderRow(entry.row, index));
  });

  // 交互的触发行与最终总结正文留在总标题外面，其余执行内容收进总标题。
  const canvasRows = segments.flatMap((segment) => {
    const rows: ReactNode[] = segment.before.map((entry) => nodes.get(entry));
    if (segment.view !== null) {
      const item = segment.view;
      rows.push(
        <InteractionGroup
          key={`interaction-${item.index}`}
          view={item}
          open={interactionOpen(item)}
          nowMs={nowMs}
          onToggle={() => toggleInteraction(item)}
        >
          {segment.body.map((entry) => nodes.get(entry))}
        </InteractionGroup>,
      );
    }
    for (const entry of segment.after) rows.push(nodes.get(entry));
    if (segment.status !== null) {
      rows.push(
        <p
          key={`interaction-status-${segment.view?.index ?? 0}`}
          data-testid="interaction-status"
          className="interaction-status"
        >
          {segment.status}
        </p>,
      );
    }
    return rows;
  });

  return (
    <div data-testid="session-canvas" data-session-id={sessionId ?? ""}>
      <SessionHeader
        session={session ?? null}
        records={projection.records}
        decidedApprovals={decidedApprovals}
      />
      <div className="canvas-badges">
        <MemoryBadge records={shownRecords} />
        <SubagentDirectory />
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

      <div role="tablist" className="segmented canvas-tabs">
        <button
          data-testid="view-conversation"
          data-active={tab === "conversation"}
          type="button"
          className={`segment${tab === "conversation" ? " active" : ""}`}
          onClick={() => setTab("conversation")}
        >
          对话
        </button>
        <button
          data-testid="view-events"
          data-active={tab === "events"}
          type="button"
          className={`segment${tab === "events" ? " active" : ""}`}
          onClick={() => setTab("events")}
        >
          事件
        </button>
        <button
          data-testid="view-trajectory"
          data-active={tab === "trajectory"}
          type="button"
          className={`segment${tab === "trajectory" ? " active" : ""}`}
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
                className="rounded border border-line-strong px-2 py-0.5 text-neutral-300"
                onClick={() => stopReplay()}
              >
                停止
              </button>
            ) : (
              <button
                data-testid="replay-start"
                type="button"
                className="rounded border border-line-strong px-2 py-0.5 text-neutral-300 disabled:opacity-40"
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
                  replay.speed === speed ? "bg-neutral-800 text-fg" : "text-neutral-500"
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

      {tab === "conversation" ? <div className="messages">{canvasRows}</div> : null}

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

      {tab === "conversation"
        ? pending.map((message) => (
            <div
              key={`pending-${message.id}`}
              data-testid="pending-message"
              data-queued={message.queued}
              className="flex items-center gap-2 rounded bg-surface-raised px-3 py-2 text-sm text-neutral-200"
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
