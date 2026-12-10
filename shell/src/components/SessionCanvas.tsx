import { visibleCanvas } from "../core/transcript";
import { useAppStore } from "../stores/app";

export default function SessionCanvas() {
  const sessionId = useAppStore((state) => state.currentSessionId);
  const sessions = useAppStore((state) => state.sessions);
  const projection = useAppStore((state) => state.projection);
  const baseline = useAppStore((state) => state.baseline);
  const pending = useAppStore((state) => state.pending);
  const view = visibleCanvas(projection, baseline);
  const title = sessions.find((session) => session.session_id === sessionId)?.title;

  return (
    <div data-testid="session-canvas" data-session-id={sessionId ?? ""} className="space-y-2">
      <p data-testid="canvas-current" className="text-xs text-neutral-600">
        会话 {title || sessionId}
      </p>

      {view.source === "snapshot" ? (
        <p data-testid="canvas-baseline" className="text-xs text-neutral-500">
          正在同步…（已显示快照基线）
        </p>
      ) : null}

      {view.foldedTurns > 0 ? (
        <p data-testid="folded-summary" className="text-xs text-neutral-600">
          更早的 {view.foldedTurns} 轮已折叠
        </p>
      ) : null}

      {view.rows.map((row, index) =>
        row.kind === "turn" ? (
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
          </div>
        ),
      )}

      {pending.map((message) => (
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
      ))}
    </div>
  );
}
