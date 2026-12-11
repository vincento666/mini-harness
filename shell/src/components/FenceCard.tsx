import type { FenceRow } from "../core/fences";

interface FenceCardProps {
  fence: FenceRow;
  /** 原始状态码只在调试模式下露出；默认只讲人话。 */
  showCode?: boolean;
}

/** 画布内的围栏教学卡：与同 tool_call_id 的工具卡共存，不触发全局 error-row。 */
export default function FenceCard({ fence, showCode = false }: FenceCardProps) {
  return (
    <div
      data-testid="fence-card"
      data-code={fence.code}
      className="rounded border border-amber-900 bg-amber-950/20 px-3 py-2 text-xs text-amber-200"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium text-amber-100">{fence.text}</span>
        {showCode ? (
          <code
            data-testid="fence-code"
            className="rounded bg-neutral-900 px-1 font-mono text-neutral-100"
          >
            {fence.code}
          </code>
        ) : null}
        {fence.path === null ? null : (
          <span className="truncate text-amber-300">{fence.path}</span>
        )}
      </div>
      {fence.detail === null || fence.detail === "" ? null : (
        <p className="mt-1 whitespace-pre-wrap text-amber-300/90">{fence.detail}</p>
      )}
    </div>
  );
}
