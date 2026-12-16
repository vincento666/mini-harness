import { useEffect, useRef, useState } from "react";
import Composer from "./components/Composer";
import RightRail from "./components/RightRail";
import SessionCanvas from "./components/SessionCanvas";
import SessionSidebar from "./components/SessionSidebar";
import StartDialog from "./components/StartDialog";
import TodoDock from "./components/TodoDock";
import TokenModal from "./components/TokenModal";
import Icon from "./components/icons";
import { isProviderConfigured } from "./core/provider-presets";
import { applyTheme, watchSystemTheme } from "./runtime/theme";
import { useAppStore } from "./stores/app";

/** 首开引导背后的应用骨架：只描出侧栏/画布/工具栏，给遮罩一层可压暗的底色。 */
function StartBackdrop() {
  return (
    <div data-testid="start-backdrop" aria-hidden="true" className="flex h-screen bg-surface">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line">
        <div className="flex items-center justify-between border-b border-line px-2 py-1">
          <span className="px-1 text-sm font-medium text-fg">会话</span>
          <div className="flex items-center gap-1 px-1 text-fg-muted">
            <Icon name="plus" size={14} />
            <Icon name="folder-plus" size={14} />
            <Icon name="gear" size={14} />
          </div>
        </div>
        <p className="px-3 py-2 text-xs text-fg-muted">暂无会话</p>
        <div className="mt-1 flex items-center gap-1 px-3 py-1 text-xs text-fg-muted">
          <Icon name="folder" size={12} />
          <span>未分组</span>
        </div>
      </aside>
      <main className="flex min-w-0 flex-1 flex-col">
        <div className="h-10 border-b border-line" />
        <div className="flex-1 p-4 text-sm text-fg-muted">选择或新建一个会话</div>
      </main>
      <aside className="hidden w-10 shrink-0 border-l border-line min-[1000px]:block" />
    </div>
  );
}

export default function App() {
  const phase = useAppStore((state) => state.phase);
  const health = useAppStore((state) => state.health);
  const error = useAppStore((state) => state.error);
  const sessions = useAppStore((state) => state.sessions);
  const sessionsLoaded = useAppStore((state) => state.sessionsLoaded);
  const settings = useAppStore((state) => state.settings);
  const providers = useAppStore((state) => state.providers);
  const providersLoaded = useAppStore((state) => state.providersLoaded);
  const loadProviders = useAppStore((state) => state.loadProviders);
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const tokenInvalid = useAppStore((state) => state.tokenInvalid);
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
  /** 本轮已跳过启动引导；配置 provider 后 `guide` 自然为 false。 */
  const [startDismissed, setStartDismissed] = useState(false);
  /** 首开（没有宿主令牌）已进过引导：补完令牌后不因列表还没加载完就把表单卸掉。 */
  const guidePinned = useRef(false);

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
    void loadProviders();
    return watchSessions();
  }, [phase, loadSessions, loadProviders, watchSessions]);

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

  // provider 以宿主记录为准；旧版存在 localStorage 里的档案（api_key_env 口径）仍算已配置。
  const providerMissing =
    providers.length === 0 && !isProviderConfigured(settings.profiles);

  // 首次打开且没配 provider：先给引导，不再先弹令牌窗；令牌窗只在该引导关闭后出现。
  // 引导在「补宿主令牌」时会跨 no-token → ready 两个相位，所以它始终占同一个子位置，
  // 不让相位切换把表单卸载掉（否则模型列表那一步就丢了）。
  const guide =
    !startDismissed &&
    (phase === "no-token"
      ? providerMissing && !tokenInvalid
      : // 首开时引导已经开着：补令牌会经过 checking，保存完 provider 还要选模型，
        // 只有人自己关掉才收起，中途任何相位切换都不得卸载表单。
        guidePinned.current ||
        (phase === "ready" &&
          providerMissing &&
          providersLoaded &&
          sessionsLoaded &&
          sessions.length === 0));

  // 引导一旦露过面就由人关：补令牌、存 provider 都会改相位/列表，
  // 中途收起会把「选默认模型」那一步一起扔掉。
  useEffect(() => {
    if (guide) guidePinned.current = true;
  }, [guide]);

  if (phase === "no-token" && !guide) {
    return <TokenModal />;
  }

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

  if (phase === "checking" && !guide) {
    return (
      <div
        data-testid="app-checking"
        className="flex h-screen items-center justify-center bg-surface text-sm text-neutral-400"
      >
        正在连接…
      </div>
    );
  }

  return (
    <div
      data-testid={phase === "ready" ? "app-ready" : "app-start"}
      className="relative flex h-screen bg-surface text-fg"
    >
      {guide ? <StartDialog onClose={() => setStartDismissed(true)} /> : null}
      {phase === "ready" ? null : <StartBackdrop />}
      {/* 壳本身在补宿主令牌前后都存在，只是还没 ready 时让位给引导背景。 */}
      <div className={phase === "ready" ? "contents" : "hidden"}>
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
    </div>
  );
}
