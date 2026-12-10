import { useEffect, useRef, useState } from "react";
import { artifactErrorText } from "../core/artifacts";
import { ApiError } from "../runtime/http";
import { loadArtifact, releaseArtifact, type LoadedArtifact } from "../runtime/artifacts";
import { useAppStore } from "../stores/app";

interface FileViewerProps {
  path: string;
  line: number | null;
}

type ViewerState =
  | { status: "loading" }
  | { status: "ok"; artifact: LoadedArtifact }
  | { status: "error"; text: string };

/** 右栏只读文件窗：与工件共用同一鉴权读取；无保存/回滚按钮。 */
export default function FileViewer({ path, line }: FileViewerProps) {
  const sessionId = useAppStore((state) => state.currentSessionId);
  const [state, setState] = useState<ViewerState>({ status: "loading" });
  const targetRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (sessionId === null) return;
    const controller = new AbortController();
    let loadedImage = false;
    setState({ status: "loading" });
    void loadArtifact(sessionId, path, controller.signal)
      .then((artifact) => {
        if (controller.signal.aborted) return;
        if (artifact.kind === "image") loadedImage = true;
        setState({ status: "ok", artifact });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        const text = error instanceof ApiError ? artifactErrorText(error.status) : "读取失败";
        setState({ status: "error", text });
      });
    return () => {
      controller.abort();
      if (loadedImage) releaseArtifact(sessionId, path);
    };
  }, [sessionId, path]);

  useEffect(() => {
    if (state.status !== "ok" || state.artifact.kind !== "text" || line === null) return;
    targetRef.current?.scrollIntoView?.({ block: "center" });
  }, [state, line]);

  const text = state.status === "ok" && state.artifact.kind === "text" ? state.artifact.text : null;
  const lines = text === null ? [] : text.split("\n");

  return (
    <section data-testid="file-viewer" data-path={path} className="flex min-h-0 flex-1 flex-col">
      <p data-testid="file-path" className="truncate pb-2 text-xs text-neutral-400">
        {path}
      </p>
      {state.status === "loading" ? (
        <p className="text-xs text-neutral-500">读取中…</p>
      ) : state.status === "error" ? (
        <p data-testid="file-error" className="text-xs text-red-400">
          {state.text}
        </p>
      ) : state.artifact.kind === "unsupported" ? (
        <p data-testid="file-unsupported" className="text-xs text-neutral-500">
          {artifactErrorText(415)}
        </p>
      ) : state.artifact.kind === "image" ? (
        <img
          data-testid="file-image"
          src={state.artifact.url}
          alt={path}
          className="max-w-full rounded border border-neutral-800 object-contain"
        />
      ) : (
        <div className="min-h-0 flex-1 overflow-auto rounded border border-neutral-800 bg-black/20 p-2 font-mono text-xs text-neutral-300">
          {lines.map((content, index) => {
            const number = index + 1;
            const highlighted = line !== null && number === line;
            return (
              <div
                key={number}
                ref={highlighted ? targetRef : undefined}
                data-testid="file-line"
                data-line={number}
                data-highlight={highlighted}
                className={highlighted ? "bg-amber-950/40 text-amber-200" : undefined}
              >
                <span className="select-none pr-3 text-neutral-600">{number}</span>
                {content}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
