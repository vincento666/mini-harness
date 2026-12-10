import { useEffect } from "react";
import Composer from "./components/Composer";
import SessionSidebar from "./components/SessionSidebar";
import TokenModal from "./components/TokenModal";
import { useAppStore } from "./stores/app";

export default function App() {
  const phase = useAppStore((state) => state.phase);
  const health = useAppStore((state) => state.health);
  const error = useAppStore((state) => state.error);
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const pending = useAppStore((state) => state.pending);
  const bootstrap = useAppStore((state) => state.bootstrap);
  const loadSessions = useAppStore((state) => state.loadSessions);
  const watchSessions = useAppStore((state) => state.watchSessions);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  useEffect(() => {
    if (phase !== "ready") return;
    void loadSessions();
    return watchSessions();
  }, [phase, loadSessions, watchSessions]);

  if (phase === "no-token") return <TokenModal />;

  if (phase === "incompatible") {
    return (
      <div
        data-testid="incompatible-banner"
        className="flex h-screen flex-col items-center justify-center gap-2 bg-neutral-950 text-neutral-100"
      >
        <p className="text-base font-medium">
          协议不兼容：需要 1，收到 {String(health?.protocol)}
        </p>
        <pre className="text-xs text-neutral-400">
          {JSON.stringify(health?.features ?? [])}
        </pre>
      </div>
    );
  }

  if (phase === "error") {
    return (
      <div
        data-testid="connection-error"
        className="flex h-screen flex-col items-center justify-center gap-3 bg-neutral-950 text-neutral-100"
      >
        <p className="text-sm text-red-400">{error}</p>
        <button
          className="rounded border border-neutral-700 px-3 py-1 text-sm"
          onClick={() => void bootstrap()}
        >
          重试
        </button>
      </div>
    );
  }

  if (phase === "checking") {
    return (
      <div
        data-testid="app-checking"
        className="flex h-screen items-center justify-center bg-neutral-950 text-sm text-neutral-400"
      >
        正在连接…
      </div>
    );
  }

  return (
    <div data-testid="app-ready" className="flex h-screen bg-neutral-950 text-neutral-100">
      <SessionSidebar />
      <main className="flex flex-1 flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto p-4">
          {currentSessionId === null ? (
            <p data-testid="canvas-empty" className="text-sm text-neutral-500">
              选择或新建一个会话
            </p>
          ) : (
            <div className="space-y-2">
              {pending.map((message) => (
                <div
                  key={message.id}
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
              <p data-testid="canvas-placeholder" className="text-xs text-neutral-600">
                会话 {currentSessionId}
              </p>
            </div>
          )}
        </div>
        {currentSessionId === null ? null : <Composer />}
      </main>
    </div>
  );
}
