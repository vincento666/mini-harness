import { useEffect, useState } from "react";
import { DOWNLOAD_URL, formatBytes, updaterBridge, type UpdaterState } from "../runtime/updater";

function statusText(state: UpdaterState | null): string {
  if (state === null) return "尚未检查更新";
  switch (state.phase) {
    case "idle":
      return "尚未检查更新";
    case "checking":
      return "正在检查更新…";
    case "up-to-date":
      return "已是最新版本";
    case "available":
      return state.message ?? `发现新版本 ${state.version ?? ""}`;
    case "downloading":
      return `正在下载 ${state.percent}%`;
    case "downloaded":
      return state.message ?? "新版本已下载，重启后安装";
    case "installing":
      return "正在重启并安装…";
    case "error":
      return state.message ?? "检查更新失败";
    case "unsupported":
      return state.message ?? "当前版本不支持自动更新";
    default:
      return "";
  }
}

/** 「关于 mini-harness」里的更新区块；浏览器里没有桥，整块不渲染。 */
export default function UpdatePanel() {
  const bridge = updaterBridge();
  const [state, setState] = useState<UpdaterState | null>(null);
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (bridge === null) return;
    let alive = true;
    void bridge.state().then((next) => {
      if (alive) setState(next);
    });
    const unsubscribe = bridge.subscribe((next) => setState(next));
    return () => {
      alive = false;
      unsubscribe();
    };
  }, [bridge]);

  if (bridge === null) return null;

  const phase = state?.phase ?? "idle";
  const busy = pending || phase === "checking" || phase === "downloading" || phase === "installing";
  const canCheck = state?.canCheck ?? false;
  const canDownload = phase === "available";
  const canInstall = state?.canInstall ?? false;
  const downloading = phase === "downloading";
  const failed = phase === "error";

  const run = async (action: () => Promise<unknown>): Promise<void> => {
    setPending(true);
    try {
      await action();
    } finally {
      setPending(false);
    }
  };

  return (
    <section data-testid="updater-panel" className="mt-4 space-y-2 border-t border-line pt-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-medium text-fg">更新</h3>
        <span data-testid="updater-version" className="text-xs text-fg-muted">
          当前版本 {state?.currentVersion ?? "—"}
        </span>
      </div>
      <p
        data-testid="updater-status"
        className={`text-xs ${failed ? "text-red-400" : "text-fg-secondary"}`}
        aria-live="polite"
      >
        {statusText(state)}
      </p>
      {downloading ? (
        <div className="space-y-1">
          <progress
            data-testid="updater-progress"
            className="h-1 w-full"
            value={state?.percent ?? 0}
            max={100}
          />
          <p className="text-xs text-fg-muted">
            {formatBytes(state?.transferred ?? 0)} / {formatBytes(state?.total ?? 0)}
          </p>
        </div>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        <button
          data-testid="updater-check"
          type="button"
          className="btn secondary sm"
          disabled={!canCheck || busy}
          onClick={() => void run(() => bridge.check())}
        >
          检查更新
        </button>
        {canDownload ? (
          <button
            data-testid="updater-download-update"
            type="button"
            className="btn primary sm"
            disabled={busy}
            onClick={() => void run(() => bridge.download())}
          >
            下载更新
          </button>
        ) : null}
        {canInstall ? (
          <button
            data-testid="updater-install"
            type="button"
            className="btn primary sm"
            disabled={busy}
            onClick={() => void run(() => bridge.install())}
          >
            {state?.manual ? "打开安装包" : "重启并安装"}
          </button>
        ) : null}
        {phase === "unsupported" ? (
          <a
            data-testid="updater-manual-download"
            className="text-xs text-fg-muted underline"
            href={DOWNLOAD_URL}
            target="_blank"
            rel="noreferrer"
          >
            手动下载
          </a>
        ) : null}
      </div>
      <p className="hint">
        {state?.manual
          ? "macOS 版本不自动替换：下载 dmg 后打开，把 mini-harness 拖进「应用程序」覆盖；未签名包首次打开需在「系统设置 → 隐私与安全性」点「仍要打开」。"
          : "启动后会静默检查；确认下载后才在后台下载，下载完成可再确认重启安装（正在运行的任务会被中断）。"}
      </p>
    </section>
  );
}
