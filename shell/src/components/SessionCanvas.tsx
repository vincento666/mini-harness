import { useState } from "react";
import { derivePhase } from "../core/phases";
import { visibleCanvas } from "../core/transcript";
import { useAppStore } from "../stores/app";
import EventTimeline from "./EventTimeline";
import ReasoningRow from "./ReasoningRow";
import StatusRow from "./StatusRow";
import SubagentDirectory from "./SubagentDirectory";
import ToolRow from "./ToolRow";

type CanvasTab = "conversation" | "events";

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
  const expandedTurns = useAppStore((state) => state.expandedTurns);
  const toggleTurn = useAppStore((state) => state.toggleTurn);
  const commandResults = useAppStore((state) => state.commandResults);
  const view = visibleCanvas(projection, baseline, expandedTurns);
  const phase = derivePhase(projection.records);
  const phaseRecord =
    phase?.seq === null || phase?.seq === undefined
      ? undefined
      : projection.records.find((record) => record.seq === phase.seq);
  const sinceMs = phaseRecord === undefined ? null : Date.parse(phaseRecord.ts);
  const title = sessions.find((session) => session.session_id === sessionId)?.title;
  const [tab, setTab] = useState<CanvasTab>("conversation");
  const [focusSeq, setFocusSeq] = useState<number | null>(null);

  const jumpToEvent = (seq: number) => {
    setFocusSeq(seq);
    setTab("events");
  };

  return (
    <div data-testid="session-canvas" data-session-id={sessionId ?? ""} className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <p data-testid="canvas-current" className="text-xs text-neutral-600">
          会话 {title || sessionId}
        </p>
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
      </div>

      {tab === "events" ? (
        <EventTimeline records={projection.records} focusSeq={focusSeq} />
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
              <ToolRow key={`tool-${row.seq}`} card={row.card} seq={row.seq} />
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
            ) : row.kind === "turn-summary" ? (
              row.running ? (
                <div
                  key={`turn-running-${row.seq}`}
                  data-testid="turn-summary-running"
                  data-turn={row.turn}
                  className="rounded border border-neutral-800 px-3 py-2 text-xs text-neutral-500"
                >
                  进行中
                  {row.startedAt === null || row.startedAt === undefined
                    ? null
                    : ` · ${Math.max(0, Math.floor((nowMs - Date.parse(row.startedAt)) / 1000))}s…`}
                  <span className="pl-2">· {row.steps} 步 · {row.toolCalls} 次工具调用</span>
                </div>
              ) : (
              <button
                key={`turn-summary-${row.seq}`}
                type="button"
                data-testid="turn-summary"
                data-turn={row.turn}
                data-expanded={expandedTurns.has(row.turn)}
                aria-expanded={expandedTurns.has(row.turn)}
                onClick={() => toggleTurn(row.turn)}
                className="flex w-full flex-wrap items-center gap-x-2 rounded border border-neutral-800 px-3 py-2 text-left text-xs text-neutral-500 hover:text-neutral-300"
              >
                <span aria-hidden="true">{expandedTurns.has(row.turn) ? "▾" : "▸"}</span>
                <span>已完成</span>
                {row.durationS === null ? null : <span>· 用时 {row.durationS}s</span>}
                <span>· {row.steps} 步</span>
                <span>· {row.toolCalls} 次工具调用</span>
                <span className="w-full text-neutral-600">
                  {[
                    row.stats.editedFiles > 0 ? `已编辑 ${row.stats.editedFiles} 个文件` : null,
                    row.stats.readFiles > 0 ? `已读取 ${row.stats.readFiles} 个文件` : null,
                    row.stats.commands > 0 ? `已执行 ${row.stats.commands} 条命令` : null,
                  ]
                    .filter((item) => item !== null)
                    .join(" · ")}
                </span>
              </button>
              )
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
                {row.text}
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
