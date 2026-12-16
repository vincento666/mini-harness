import { useEffect, useRef, useState } from "react";
import Composer from "./components/Composer";
import RightRail from "./components/RightRail";
import SessionCanvas from "./components/SessionCanvas";
import SessionSidebar from "./components/SessionSidebar";
import StartDialog from "./components/StartDialog";
import TodoDock from "./components/TodoDock";
import TokenModal from "./components/TokenModal";
import { isProviderConfigured } from "./core/provider-presets";
import { applyTheme, watchSystemTheme } from "./runtime/theme";
import { useAppStore } from "./stores/app";

export default function App() {
  const phase = useAppStore((state) => state.phase);
  const health = useAppStore((state) => state.health);
  const error = useAppStore((state) => state.error);
  const sessions = useAppStore((state) => state.sessions);
  const sessionsLoaded = useAppStore((state) => state.sessionsLoaded);
  const settings = useAppStore((state) => state.settings);
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const lastSeq = useAppStore((state) => state.projection.lastSeq);
  const following = useAppStore((state) => state.following);
  const unreadRows = useAppStore((state) => state.unreadRows);
  const scrollRequest = useAppStore((state) => state.scrollRequest);
  const setFollowing = useAppStore((state) => state.setFollowing);
  const requestScrollToBottom = useAppStore((state) => state.requestScrollToBottom);
  const bootstrap = useAppStore((state) => state.bootstrap);
  const loadSessions = useAppStore((state) => state.loadSessions);
  const watchSessions = useAppStore((state) => state.watchSessions);
  const theme = useAppStore((state) => state.settings.display.theme);
  const rightRailOpen = useAppStore((state) => state.rightRailOpen);
  const toggleRightRail = useAppStore((state) => state.toggleRightRail);
  const scrollRef = useRef<HTMLDivElement>(null);
  /** 窄屏左栏默认收起；宽屏下该状态不生效（类名只在 max-[719px] 生效）。 */
  const [sidebarOpen, setSidebarOpen] = useState(false);
  /** 本轮已跳过启动引导；配置 provider 后 `needsStart` 自然为 false。 */
  const [startDismissed, setStartDismissed] = useState(false);

  useEffect(() => {
    applyTheme(theme);
    if (theme !== "system") return;
    return watchSystemTheme(() => applyTheme("system"));
  }, [theme]);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  useEffect(() => {
    if (phase !== "ready") return;
    void loadSessions();
    return watchSessions();
  }, [phase, loadSessions, watchSessions]);

  useEffect(() => {
    const element = scrollRef.current;
    if (element === null || !following) return;
    element.scrollTop = element.scrollHeight;
  }, [lastSeq, following]);

  useEffect(() => {
    if (scrollRequest === 0) return;
    const element = scrollRef.current;
    if (element !== null) element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
  }, [scrollRequest]);

  if (phase === "no-token") return <TokenModal />;

  if (phase === "incompatible") {
    return (
      <div
        data-testid="incompatible-banner"
        className="flex h-screen flex-col items-center justify-center gap-2 bg-surface text-fg"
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
        className="flex h-screen flex-col items-center justify-center gap-3 bg-surface text-fg"
      >
        <p className="text-sm text-red-400">{error}</p>
        <button
          className="rounded border border-line-strong px-3 py-1 text-sm"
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
        className="flex h-screen items-center justify-center bg-surface text-sm text-neutral-400"
      >
        正在连接…
      </div>
    );
  }

  // 首次启动（无会话）且还没配置 provider：先给引导，不让用户面对空表单。
  const needsStart =
    !startDismissed &&
    sessionsLoaded &&
    sessions.length === 0 &&
    !isProviderConfigured(settings.profiles);

  return (
    <div data-testid="app-ready" className="relative flex h-screen bg-surface text-fg">
      {needsStart ? <StartDialog onClose={() => setStartDismissed(true)} /> : null}
      {sidebarOpen ? (
        <button
          type="button"
          data-testid="sidebar-backdrop"
          aria-label="关闭会话栏"
          className="fixed inset-0 z-scrim hidden bg-black/40 max-[719px]:block"
          onClick={() => setSidebarOpen(false)}
        />
      ) : null}
      <SessionSidebar open={sidebarOpen} onSelect={() => setSidebarOpen(false)} />
      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <div className="hidden items-center gap-2 border-b border-neutral-800 px-3 py-1 max-[719px]:flex">
          <button
            type="button"
            data-testid="sidebar-toggle"
            aria-expanded={sidebarOpen}
            className="rounded border border-line-strong px-2 py-1 text-xs text-neutral-300"
            onClick={() => setSidebarOpen((open) => !open)}
          >
            会话
          </button>
        </div>
        <div
          ref={scrollRef}
          data-testid="canvas-scroll"
          className="flex-1 overflow-y-auto p-4"
          onScroll={() => {
            const element = scrollRef.current;
            if (element === null) return;
            const atBottom =
              element.scrollHeight - element.scrollTop - element.clientHeight <= 8;
            if (atBottom) {
              if (!following) setFollowing(true);
            } else if (following) {
              setFollowing(false);
            }
          }}
        >
          {currentSessionId === null ? (
            <p data-testid="canvas-empty" className="text-sm text-neutral-500">
              选择或新建一个会话
            </p>
          ) : (
            <SessionCanvas />
          )}
          {currentSessionId !== null && !following && unreadRows > 0 ? (
            <div className="sticky bottom-2 flex justify-end">
              <button
                type="button"
                data-testid="back-to-bottom"
                className="rounded-full border border-line-strong bg-surface-raised px-3 py-1 text-xs text-neutral-300 shadow-float"
                onClick={() => requestScrollToBottom()}
              >
                ↓ 回到最新{unreadRows > 0 ? `（${unreadRows}）` : ""}
              </button>
            </div>
          ) : null}
        </div>
        {currentSessionId === null ? null : <TodoDock />}
        {currentSessionId === null ? null : <Composer />}
      </main>
      {rightRailOpen ? (
        <button
          type="button"
          data-testid="rail-backdrop"
          aria-label="关闭工具栏"
          className="absolute inset-0 z-scrim hidden bg-black/40 max-[999px]:block"
          onClick={() => toggleRightRail()}
        />
      ) : null}
      <RightRail />
    </div>
  );
}
