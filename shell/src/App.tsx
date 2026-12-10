import { useEffect } from "react";
import TokenModal from "./components/TokenModal";
import { useAppStore } from "./stores/app";

export default function App() {
  const phase = useAppStore((state) => state.phase);
  const health = useAppStore((state) => state.health);
  const error = useAppStore((state) => state.error);
  const bootstrap = useAppStore((state) => state.bootstrap);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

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
    <div
      data-testid="app-ready"
      className="flex h-screen flex-col bg-neutral-950 text-neutral-100"
    >
      <main className="flex flex-1 items-center justify-center text-sm text-neutral-400">
        mini-harness shell
      </main>
    </div>
  );
}
