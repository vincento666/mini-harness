import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
} from "react";
import Composer from "./components/Composer";
import RightRail from "./components/RightRail";
import SessionCanvas from "./components/SessionCanvas";
import SessionSidebar from "./components/SessionSidebar";
import SessionTopBar from "./components/SessionTopBar";
import ScheduleMain from "./components/schedule/ScheduleMain";
import StartDialog from "./components/StartDialog";
import TodoDock from "./components/TodoDock";
import TokenModal from "./components/TokenModal";
import Icon from "./components/icons";
import { isProviderConfigured } from "./core/provider-presets";
import { clampLayout, clampRail, clampSidebar, type LayoutWidths } from "./core/layout";
import { applyTheme, watchSystemTheme } from "./runtime/theme";
import { loadLayout, saveLayout } from "./runtime/prefs";
import { useAppStore } from "./stores/app";
import { useScheduleStore } from "./stores/schedule";

/** 首开引导背后的应用骨架：按真实三栏铺满整屏，尺寸与真壳对齐，收起引导时不跳变。 */
function StartBackdrop() {
  return (
    <div data-testid="start-backdrop" aria-hidden="true" className="flex h-screen flex-1 bg-surface">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line">
        <div
          data-testid="start-backdrop-header"
          className="flex h-7 items-center justify-between px-3"
        >
          <span className="px-1 text-sm font-medium text-fg">会话</span>
          <div className="flex items-center">
            {(["plus", "folder-plus", "gear"] as const).map((name) => (
              <span
                key={name}
                className="inline-flex h-6 w-6 items-center justify-center text-fg-muted"
              >
                <Icon name={name} />
              </span>
            ))}
          </div>
        </div>
        <p className="p-3 text-xs text-fg-muted">暂无会话</p>
      </aside>
      <main className="flex min-w-0 flex-1 flex-col">
        <div className="hidden items-center gap-2 border-b border-neutral-800 px-3 py-1 max-[719px]:flex">
          <span className="rounded border border-line-strong px-2 py-1 text-xs text-neutral-300">
            会话
          </span>
        </div>
        <div className="flex-1 p-4 text-sm text-neutral-500">选择或新建一个会话</div>
      </main>
      <aside className="w-10 shrink-0 border-l border-neutral-800 bg-surface" />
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
  const createError = useAppStore((state) => state.createError);
  const tokenInvalid = useAppStore((state) => state.tokenInvalid);
  const lastSeq = useAppStore((state) => state.projection.lastSeq);
  const following = useAppStore((state) => state.following);
  const unreadRows = useAppStore((state) => state.unreadRows);
  const scrollRequest = useAppStore((state) => state.scrollRequest);
  const anchorRequest = useAppStore((state) => state.anchorRequest);
  const setFollowing = useAppStore((state) => state.setFollowing);
  const requestScrollToBottom = useAppStore((state) => state.requestScrollToBottom);
  const bootstrap = useAppStore((state) => state.bootstrap);
  const loadSessions = useAppStore((state) => state.loadSessions);
  const watchSessions = useAppStore((state) => state.watchSessions);
  const theme = useAppStore((state) => state.settings.display.theme);
  const rightRailOpen = useAppStore((state) => state.rightRailOpen);
  const toggleRightRail = useAppStore((state) => state.toggleRightRail);
  const scheduleOpen = useScheduleStore((state) => state.open);
  const scrollRef = useRef<HTMLDivElement>(null);
  /** 门户 composer 的落点：回车发送后新会话的 dock 从这里接手，做一次 FLIP 位移。 */
  const portalComposerRef = useRef<HTMLDivElement>(null);
  const dockComposerRef = useRef<HTMLDivElement>(null);
  const portalComposerTop = useRef<number | null>(null);
  const previousSessionId = useRef<string | null>(currentSessionId);
  /** 窄屏左栏默认收起；宽屏下该状态不生效（类名只在 max-[719px] 生效）。 */
  const [sidebarOpen, setSidebarOpen] = useState(false);
  /** 桌面端左栏收起；只影响 >=720px，窄屏仍走覆盖层。 */
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  /** 三栏宽度：左栏/右栏各自拖拽，夹取见 `core/layout`；拖完落 localStorage。 */
  const [layout, setLayout] = useState<LayoutWidths>(() => loadLayout());
  const layoutRef = useRef(layout);
  const resizing = useRef<{
    side: "sidebar" | "rail";
    startX: number;
    startWidth: number;
  } | null>(null);

  useEffect(() => {
    layoutRef.current = layout;
  }, [layout]);

  // 窗口变窄时同一条夹取规则兜底，避免主会话区被挤没。
  // resize 事件比动画帧密得多：按帧合并一次夹取，拖窗口时不再每个事件都重排三栏（UAT-Bug9）。
  useEffect(() => {
    let handle: number | null = null;
    const onResize = () => {
      if (handle !== null) return;
      handle = requestAnimationFrame(() => {
        handle = null;
        setLayout((current) => clampLayout(current, window.innerWidth));
      });
    };
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      if (handle !== null) cancelAnimationFrame(handle);
    };
  }, []);

  function beginResize(side: "sidebar" | "rail") {
    return (event: ReactPointerEvent<HTMLDivElement>) => {
      event.preventDefault();
      resizing.current = {
        side,
        startX: event.clientX,
        startWidth: side === "sidebar" ? layoutRef.current.sidebar : layoutRef.current.rail,
      };
      event.currentTarget.setPointerCapture(event.pointerId);
    };
  }

  function moveResize(event: ReactPointerEvent<HTMLDivElement>) {
    const drag = resizing.current;
    if (drag === null) return;
    const delta = event.clientX - drag.startX;
    setLayout((current) =>
      drag.side === "sidebar"
        ? {
            ...current,
            sidebar: clampSidebar(drag.startWidth + delta, window.innerWidth, current.rail),
          }
        : {
            ...current,
            rail: clampRail(drag.startWidth - delta, window.innerWidth, current.sidebar),
          },
    );
  }

  function endResize(event: ReactPointerEvent<HTMLDivElement>) {
    if (resizing.current === null) return;
    resizing.current = null;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    saveLayout(layoutRef.current);
  }
  /** 本轮已跳过启动引导；配置 provider 后 `guide` 自然为 false。 */
  const [startDismissed, setStartDismissed] = useState(false);
  /** 人主动点「配置模型服务」：无视自动引导条件，直接复用同一张卡片。 */
  const [startRequested, setStartRequested] = useState(false);
  /** 首开（没有宿主令牌）已进过引导：补完令牌后不因列表还没加载完就把表单卸掉。 */
  const guidePinned = useRef(false);

  function openProviderSetup() {
    setStartDismissed(false);
    setStartRequested(true);
  }

  function dismissProviderSetup() {
    setStartDismissed(true);
    setStartRequested(false);
  }

  useEffect(() => {
    applyTheme(theme);
    if (theme !== "system") return;
    return watchSystemTheme(() => applyTheme("system"));
  }, [theme]);

  useEffect(() => {
    const element = portalComposerRef.current;
    if (element === null) return;
    portalComposerTop.current = element.getBoundingClientRect().top;
  });

  // 门户 → 会话：composer 从居中的落位滑到 dock，位移用一次 FLIP 衔接，
  // 布局切换的瞬间不闪跳；减少动效时直接落位。
  useLayoutEffect(() => {
    const previous = previousSessionId.current;
    previousSessionId.current = currentSessionId;
    if (previous !== null || currentSessionId === null) return;
    const from = portalComposerTop.current;
    portalComposerTop.current = null;
    const element = dockComposerRef.current;
    if (from === null || element === null) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const delta = from - element.getBoundingClientRect().top;
    if (Math.abs(delta) < 1) return;
    element.style.transition = "none";
    element.style.transform = `translateY(${delta}px)`;
    void element.offsetHeight;
    requestAnimationFrame(() => {
      element.style.transition = "transform 300ms cubic-bezier(0.4, 0, 0.2, 1)";
      element.style.transform = "translateY(0)";
    });
    const settle = () => {
      element.style.transition = "";
      element.style.transform = "";
      element.removeEventListener("transitionend", settle);
    };
    element.addEventListener("transitionend", settle);
  }, [currentSessionId]);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);



  useEffect(() => {
    if (phase !== "ready") return;
    void loadSessions();
    void loadProviders();
    return watchSessions();
  }, [phase, loadSessions, loadProviders, watchSessions]);

  const tailRef = useRef<HTMLDivElement>(null);
  /** 正在把新用户消息钉在视口上缘；用户一上翻就置 false，之后不再动滚动。 */
  const anchoring = useRef(false);
  /** 最近一次程序化滚动后的 scrollTop：用来把随之而来的 scroll 事件认出来。 */
  const programmaticTop = useRef<number | null>(null);
  /** 锚定目标当前应在的 scrollTop；用来区分「用户上翻」与布局补偿的小位移。 */
  const anchorTop = useRef<number | null>(null);

  /**
   * 把最新一条用户消息顶到视口上缘：尾垫补足下方空间，流式内容从它下面向下长。
   * 只在用户没上翻时逐帧重钉；上翻后不再抢滚动（见 onScroll）。
   */
  const pinLatestUser = useCallback(() => {
    const element = scrollRef.current;
    if (element === null) return;
    const rows = element.querySelectorAll<HTMLElement>(
      '[data-testid="pending-message"], [data-testid="message-row"][data-role="user"]',
    );
    const target = rows[rows.length - 1];
    if (target === undefined) return;
    const top =
      target.getBoundingClientRect().top - element.getBoundingClientRect().top + element.scrollTop;
    const tail = tailRef.current;
    const tailHeight = tail?.offsetHeight ?? 0;
    const content = element.scrollHeight - tailHeight;
    const needed = Math.max(0, Math.ceil(top + element.clientHeight - content));
    if (tail !== null && Math.abs(needed - tailHeight) > 0.5) tail.style.height = `${needed}px`;
    const goal = Math.max(0, Math.round(top));
    anchorTop.current = goal;
    if (Math.abs(element.scrollTop - goal) > 1) {
      element.scrollTop = goal;
      programmaticTop.current = element.scrollTop;
    }
  }, []);

  // 发出新消息后先钉住它，再关掉跟随：流式期间不再把视口往底部拽。
  useEffect(() => {
    if (anchorRequest === 0) return;
    anchoring.current = true;
    setFollowing(false);
    let second = 0;
    const first = requestAnimationFrame(() => {
      pinLatestUser();
      second = requestAnimationFrame(() => pinLatestUser());
    });
    return () => {
      cancelAnimationFrame(first);
      cancelAnimationFrame(second);
    };
  }, [anchorRequest, pinLatestUser, setFollowing]);

  useEffect(() => {
    const element = scrollRef.current;
    if (element === null) return;
    if (following) {
      anchoring.current = false;
      anchorTop.current = null;
      if (tailRef.current !== null) tailRef.current.style.height = "0px";
      element.scrollTop = element.scrollHeight;
      return;
    }
    if (anchoring.current) pinLatestUser();
  }, [lastSeq, following, pinLatestUser]);

  // 换会话：尾垫与钉住状态都不带到下一段会话。
  useEffect(() => {
    anchoring.current = false;
    anchorTop.current = null;
    programmaticTop.current = null;
    if (tailRef.current !== null) tailRef.current.style.height = "0px";
  }, [currentSessionId]);

  // 滚轮/触摸是明确的上翻意图：立刻停止钉住，不跟流式抢滚动。
  useEffect(() => {
    const element = scrollRef.current;
    if (element === null) return;
    const stop = () => {
      anchoring.current = false;
      anchorTop.current = null;
    };
    element.addEventListener("wheel", stop, { passive: true });
    element.addEventListener("touchmove", stop, { passive: true });
    return () => {
      element.removeEventListener("wheel", stop);
      element.removeEventListener("touchmove", stop);
    };
  }, [currentSessionId]);

  // 视口变宽/变窄会改变上方历史的高度：钉住期间按新布局重钉，消息不漂走。
  useEffect(() => {
    const onResize = () => {
      if (!anchoring.current) return;
      requestAnimationFrame(() => {
        if (anchoring.current) pinLatestUser();
      });
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [pinLatestUser]);

  useEffect(() => {
    if (scrollRequest === 0) return;
    const element = scrollRef.current;
    if (element !== null) element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
  }, [scrollRequest]);

  // provider 以宿主记录为准；旧版存在 localStorage 里的档案（api_key_env 口径）仍算已配置。
  const providerMissing =
    providers.length === 0 && !isProviderConfigured(settings.profiles);
  // 壳能不能直接建会话：宿主侧默认 provider 或旧档案至少有一个；否则先给出配置入口。
  const shellProviderReady =
    settings.default_provider_id !== undefined || isProviderConfigured(settings.profiles);
  const providerUnset = providersLoaded && !shellProviderReady;

  // 首次打开且没配 provider：先给引导，不再先弹令牌窗；令牌窗只在该引导关闭后出现。
  // 引导在「补宿主令牌」时会跨 no-token → ready 两个相位，所以它始终占同一个子位置，
  // 不让相位切换把表单卸载掉（否则模型列表那一步就丢了）。
  const guide =
    startRequested ||
    (!startDismissed &&
      (phase === "no-token"
        ? providerMissing && !tokenInvalid
        : // 首开时引导已经开着：补令牌会经过 checking，保存完 provider 还要选模型，
          // 只有人自己关掉才收起，中途任何相位切换都不得卸载表单。
          guidePinned.current ||
          (phase === "ready" &&
            providerMissing &&
            providersLoaded &&
            sessionsLoaded &&
            sessions.length === 0)));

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
      className="relative flex h-screen flex-1 bg-surface text-fg"
    >
      {guide ? <StartDialog onClose={dismissProviderSetup} /> : null}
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
      <div
        className={`app${sidebarCollapsed ? " side-collapsed" : ""}`}
        style={
          {
            "--sidebar-width": `${layout.sidebar}px`,
            "--rail-width": `${layout.rail}px`,
          } as CSSProperties
        }
      >
      <SessionSidebar open={sidebarOpen} onSelect={() => setSidebarOpen(false)} onCollapse={() => setSidebarCollapsed(true)} />
      <div
        data-testid="sidebar-resizer"
        role="separator"
        aria-orientation="vertical"
        aria-label="调整左栏宽度"
        className="split-handle"
        onPointerDown={beginResize("sidebar")}
        onPointerMove={moveResize}
        onPointerUp={endResize}
        onPointerCancel={endResize}
      />
      <main className="main">
        <header className="topbar">
          <div className="mobile-brand">
            <Icon name="plus" size={14} />
            <span className="wordmark" style={{ fontSize: 12 }}>mini-harness</span>
          </div>
          <div className="top-actions">
            <button
              type="button"
              data-testid="sidebar-toggle"
              aria-expanded={sidebarOpen}
              className="icon-btn topbar-toggle"
              onClick={() => setSidebarOpen((open) => !open)}
            >
              <Icon name="panel-left" />
            </button>
          </div>
        </header>
        {scheduleOpen ? <ScheduleMain sidebarCollapsed={sidebarCollapsed} onExpandSidebar={() => setSidebarCollapsed(false)} /> : null}
        {scheduleOpen ? null : currentSessionId === null ? null : <SessionTopBar sidebarCollapsed={sidebarCollapsed} onExpandSidebar={() => setSidebarCollapsed(false)} />}
        {scheduleOpen ? null : (
        <>
        <div
          ref={scrollRef}
          data-testid="canvas-scroll"
          className={`canvas${currentSessionId === null ? " portal-canvas" : ""}`}
          onScroll={() => {
            const element = scrollRef.current;
            if (element === null) return;
            // 程序化滚动（钉新消息 / 跟随底部）不是用户意图：认出来就跳过，
            // 否则刚钉住的视口会被自己的 scroll 事件判成「已到底」又拉回去。
            if (programmaticTop.current !== null) {
              const mine = Math.abs(element.scrollTop - programmaticTop.current) <= 1;
              programmaticTop.current = null;
              if (mine) return;
            }
            // 锚定期间：尾垫与真实消息换位会让浏览器补偿几像素，不算用户操作。
            // 只有明显偏离锚点（或 wheel/touchmove）才停止钉住，避免抢滚动。
            if (
              anchoring.current &&
              anchorTop.current !== null &&
              Math.abs(element.scrollTop - anchorTop.current) <= 8
            ) {
              return;
            }
            anchoring.current = false;
            const atBottom =
              element.scrollHeight - element.scrollTop - element.clientHeight <= 8;
            if (atBottom) {
              if (!following) setFollowing(true);
            } else if (following) {
              setFollowing(false);
            }
          }}
        >
          <div className="canvas-inner">
          {currentSessionId === null ? (
            <div className="portal" data-testid="canvas-empty">
              <div className="portal-greeting">
                <h1 className="portal-title">今天先做哪一件？</h1>
                <p className="portal-sub">描述任务、贴上报错，或直接拖文件进来</p>
              </div>
              <div className="composer-dock" ref={portalComposerRef}>
                <div className="composer-inner">
                  <Composer />
                </div>
              </div>
              <p className="portal-hint">会话与文件都保留在本机 · 审批与沙箱默认开启</p>
              {createError === null ? null : (
                <p data-testid="portal-error" className="mt-2 text-center text-xs text-red-400">
                  {createError}
                </p>
              )}
              {providerUnset ? (
                <div className="mt-3 text-center">
                  <button
                    data-testid="configure-provider"
                    type="button"
                    className="btn ghost sm"
                    onClick={openProviderSetup}
                  >
                    配置模型服务
                  </button>
                </div>
              ) : null}
            </div>
          ) : (
            <SessionCanvas />
          )}
          {/* 尾垫：把新用户消息顶到视口上缘后，靠它给下方流式内容留出增长空间。 */}
          {currentSessionId === null ? null : (
            <div ref={tailRef} data-testid="canvas-tail" aria-hidden="true" />
          )}
          </div>
        </div>
        {currentSessionId === null ? null : <TodoDock />}
        {currentSessionId !== null && !following ? (
          <div data-testid="back-to-bottom-row" className="back-to-latest-row">
            <button
              type="button"
              data-testid="back-to-bottom"
              data-count={unreadRows}
              aria-label={unreadRows > 0 ? `回到最新（${unreadRows} 条新内容）` : "回到最新"}
              title={unreadRows > 0 ? `回到最新（${unreadRows} 条新内容）` : "回到最新"}
              className="back-to-latest"
              onClick={() => requestScrollToBottom()}
            >
              <Icon name="arrow-down" size={14} />
            </button>
          </div>
        ) : null}
        {currentSessionId === null ? null : (
          <div className="composer-dock" ref={dockComposerRef}>
            <div className="composer-inner">
              <Composer />
            </div>
          </div>
        )}
        </>
        )}
      </main>
      {rightRailOpen ? (
        <>
          <div
            data-testid="rail-resizer"
            role="separator"
            aria-orientation="vertical"
            aria-label="调整右栏宽度"
            className="split-handle"
            onPointerDown={beginResize("rail")}
            onPointerMove={moveResize}
            onPointerUp={endResize}
            onPointerCancel={endResize}
          />
          <button
            type="button"
            data-testid="rail-backdrop"
            aria-label="关闭工具栏"
            className="fixed inset-0 z-scrim hidden bg-black/40 max-[999px]:block"
            onClick={() => toggleRightRail()}
          />
        </>
      ) : null}
      <RightRail />
      </div>
      </div>
    </div>
  );
}
