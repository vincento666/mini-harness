interface Props {
  code: string;
  detail: string;
}

export default function ContextBanner({ code, detail }: Props) {
  return (
    <div
      data-testid="context-banner"
      data-code={code}
      className="rounded border border-red-900 bg-red-950/40 px-3 py-2 text-xs text-red-300"
    >
      <div className="font-medium">上下文超出窗口预算</div>
      <div className="mt-1 text-red-400">
        {code}
        {detail === "" ? null : `：${detail}`}
      </div>
    </div>
  );
}
