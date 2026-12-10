import { useMemo, useState } from "react";
import { stepTiming, toolCards } from "../core/tools";
import { useAppStore } from "../stores/app";

type DetailTab = "summary" | "payload" | "result" | "timing";

const TAB_LABELS: Record<DetailTab, string> = {
  summary: "Summary",
  payload: "Payload",
  result: "Result",
  timing: "Timing",
};

/** 右栏壳：S1 提供工具详情四 tab；Schema 无协议来源，不显示。 */
export default function RightRail() {
  const [open, setOpen] = useState(true);
  const [tab, setTab] = useState<DetailTab>("summary");
  const projection = useAppStore((state) => state.projection);
  const selectedCallId = useAppStore((state) => state.selectedToolCallId);
  const selectTool = useAppStore((state) => state.selectTool);

  const cards = useMemo(() => toolCards(projection.records), [projection.records]);
  const card = cards.find((item) => item.callId === selectedCallId);
  const timingMs = card === undefined ? null : stepTiming(projection.records, card.stepId);

  return (
    <aside
      data-testid="right-rail"
      data-collapsed={!open}
      className={`flex shrink-0 flex-col border-l border-neutral-800 bg-neutral-950 p-2 ${
        open ? "w-80" : "w-10"
      }`}
    >
      <button
        data-testid="right-rail-toggle"
        type="button"
        className="self-start rounded border border-neutral-700 px-2 py-1 text-xs text-neutral-400"
        onClick={() => setOpen((current) => !current)}
      >
        {open ? "收起" : "展开"}
      </button>
      {open ? (
        card === undefined ? (
          <p data-testid="right-rail-empty" className="pt-3 text-xs text-neutral-600">
            选择一张工具卡的「详情」
          </p>
        ) : (
          <div data-testid="tool-detail" data-call-id={card.callId} className="flex min-h-0 flex-1 flex-col pt-3">
            <div className="flex items-center justify-between gap-2">
              <p className="truncate text-xs font-medium text-neutral-200">{card.name}</p>
              <button
                type="button"
                data-testid="tool-detail-close"
                className="text-xs text-neutral-500 hover:text-neutral-300"
                onClick={() => selectTool(null)}
              >
                关闭
              </button>
            </div>
            <div role="tablist" className="mt-2 flex gap-1 border-b border-neutral-800 pb-1">
              {(Object.keys(TAB_LABELS) as DetailTab[]).map((item) => (
                <button
                  key={item}
                  type="button"
                  data-testid={`tool-tab-${item}`}
                  aria-selected={tab === item}
                  className={`rounded px-2 py-0.5 text-xs ${
                    tab === item ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
                  }`}
                  onClick={() => setTab(item)}
                >
                  {TAB_LABELS[item]}
                </button>
              ))}
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto pt-2 text-xs text-neutral-300">
              {tab === "summary" ? (
                <div data-testid="tool-summary" className="space-y-1">
                  <p>{card.summary}</p>
                  {card.detail === null ? null : <p className="text-neutral-500">{card.detail}</p>}
                  {card.stat === null ? null : <p className="text-neutral-500">{card.stat}</p>}
                  <p className="text-neutral-500">状态：{card.status}</p>
                </div>
              ) : null}
              {tab === "payload" ? (
                <pre className="whitespace-pre-wrap">{JSON.stringify(card.args, null, 2)}</pre>
              ) : null}
              {tab === "result" ? (
                <div className="space-y-1">
                  <p className="text-neutral-500">outcome：{card.outcome ?? "（未完成）"}</p>
                  <pre className="whitespace-pre-wrap">{card.resultText ?? "（无内容）"}</pre>
                </div>
              ) : null}
              {tab === "timing" ? (
                <p data-testid="tool-timing">
                  {timingMs === null ? "进行中" : `${(timingMs / 1000).toFixed(1)}s`}
                </p>
              ) : null}
            </div>
          </div>
        )
      ) : null}
    </aside>
  );
}
