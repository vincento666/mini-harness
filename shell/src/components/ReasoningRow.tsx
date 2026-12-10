import { useEffect, useRef, useState } from "react";

function lines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
}

function firstLine(text: string): string {
  return lines(text)[0] ?? "";
}

function latestLine(text: string): string {
  const all = lines(text);
  return all.length === 0 ? "" : all[all.length - 1];
}

interface ReasoningRowProps {
  text: string;
  running: boolean;
  seq: number;
}

/** 思考行三段式：流式跟随最新非空行，展开后停止跟随，定稿后回到首行摘要。 */
export default function ReasoningRow({ text, running, seq }: ReasoningRowProps) {
  const [expanded, setExpanded] = useState(false);
  const summaryRef = useRef<HTMLSpanElement>(null);

  const summary = running && !expanded ? latestLine(text) : firstLine(text);

  useEffect(() => {
    if (!running || expanded) return;
    const element = summaryRef.current;
    if (element !== null) element.scrollLeft = element.scrollWidth;
  }, [running, expanded, summary]);

  return (
    <div
      data-testid="reasoning-row"
      data-running={running}
      data-expanded={expanded}
      data-seq={seq}
      className="rounded border border-neutral-800 px-3 py-2 text-xs text-neutral-400"
    >
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls={`reasoning-body-${seq}`}
        onClick={() => setExpanded((value) => !value)}
        className="flex w-full items-center gap-2 text-left text-neutral-500 hover:text-neutral-300"
      >
        <span aria-hidden="true">{expanded ? "▾" : "▸"}</span>
        <span className="shrink-0" aria-live="polite">
          {running ? "正在思考" : "已深度思考"}
        </span>
        {expanded ? null : (
          <span ref={summaryRef} className="flex-1 overflow-hidden whitespace-nowrap text-neutral-600">
            {summary}
          </span>
        )}
      </button>
      {expanded ? (
        <div id={`reasoning-body-${seq}`} className="mt-1 max-h-[141px] overflow-y-auto whitespace-pre-wrap">
          {text}
        </div>
      ) : null}
    </div>
  );
}
