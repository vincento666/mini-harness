import { useMemo, useState } from "react";
import { deriveGoal } from "../core/goals";
import { stepTiming, toolCards } from "../core/tools";
import type { RightRailTab } from "../runtime/prefs";
import { useAppStore } from "../stores/app";
import CodeChangesPanel from "./CodeChangesPanel";
import FileViewer from "./FileViewer";
import GoalSummary from "./GoalSummary";

type DetailTab = "summary" | "payload" | "result" | "timing";

const TAB_LABELS: Record<RightRailTab, string> = {
  file: "文件",
  changes: "代码变更",
  artifact: "工件",
  tool: "工具详情",
};

const DETAIL_LABELS: Record<DetailTab, string> = {
  summary: "Summary",
  payload: "Payload",
  result: "Result",
  timing: "Timing",
};

function Empty({ text }: { text: string }) {
  return (
    <p data-testid="right-rail-empty" className="pt-3 text-xs text-neutral-600">
      {text}
    </p>
  );
}

/** 右栏壳：四个页签 + 目标摘要条；展开态与选中页按会话持久化。 */
export default function RightRail() {
  const [detailTab, setDetailTab] = useState<DetailTab>("summary");
  const open = useAppStore((state) => state.rightRailOpen);
  const tab = useAppStore((state) => state.rightRailTab);
  const toggleRightRail = useAppStore((state) => state.toggleRightRail);
  const setRightRailTab = useAppStore((state) => state.setRightRailTab);
  const projection = useAppStore((state) => state.projection);
  const selectedCallId = useAppStore((state) => state.selectedToolCallId);
  const selectTool = useAppStore((state) => state.selectTool);
  const activeFile = useAppStore((state) => state.activeFile);
  const activeArtifact = useAppStore((state) => state.activeArtifact);

  const goal = useMemo(() => deriveGoal(projection.records), [projection.records]);
  const cards = useMemo(() => toolCards(projection.records), [projection.records]);
  const card = cards.find((item) => item.callId === selectedCallId);
  const timingMs = card === undefined ? null : stepTiming(projection.records, card.stepId);

  return (
    <aside
      data-testid="right-rail"
      data-collapsed={!open}
      className={`flex shrink-0 flex-col border-l border-neutral-800 bg-neutral-950 p-2 ${
        open
          ? "w-80 max-[999px]:absolute max-[999px]:inset-y-0 max-[999px]:right-0 max-[999px]:z-30 max-[999px]:shadow-xl"
          : "w-10"
      }`}
    >
      <button
        data-testid="right-rail-toggle"
        type="button"
        className="self-start rounded border border-neutral-700 px-2 py-1 text-xs text-neutral-400"
        onClick={() => toggleRightRail()}
      >
        {open ? "收起" : "展开"}
      </button>
      {open ? (
        <>
          {goal === null ? null : <GoalSummary goal={goal} />}
          <div role="tablist" className="mt-2 flex flex-wrap gap-1 border-b border-neutral-800 pb-1">
            {(Object.keys(TAB_LABELS) as RightRailTab[]).map((item) => (
              <button
                key={item}
                type="button"
                data-testid={`right-tab-${item}`}
                aria-selected={tab === item}
                onClick={() => setRightRailTab(item)}
                className={`rounded px-2 py-0.5 text-xs ${
                  tab === item ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
                }`}
              >
                {TAB_LABELS[item]}
              </button>
            ))}
          </div>
          <div className="flex min-h-0 flex-1 flex-col pt-2">
            {tab === "file" ? (
              activeFile === null ? (
                <Empty text="选择一张工具卡或内链打开文件" />
              ) : (
                <FileViewer path={activeFile.path} line={activeFile.line} />
              )
            ) : null}
            {tab === "changes" ? <CodeChangesPanel /> : null}
            {tab === "artifact" ? (
              activeArtifact === null ? (
                <Empty text="选择一张工件卡查看内容" />
              ) : (
                <FileViewer path={activeArtifact.path} line={null} />
              )
            ) : null}
            {tab === "tool" ? (
              card === undefined ? (
                <Empty text="选择一张工具卡的「详情」" />
              ) : (
                <div
                  data-testid="tool-detail"
                  data-call-id={card.callId}
                  className="flex min-h-0 flex-1 flex-col"
                >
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
                    {(Object.keys(DETAIL_LABELS) as DetailTab[]).map((item) => (
                      <button
                        key={item}
                        type="button"
                        data-testid={`tool-tab-${item}`}
                        aria-selected={detailTab === item}
                        className={`rounded px-2 py-0.5 text-xs ${
                          detailTab === item ? "bg-neutral-800 text-neutral-100" : "text-neutral-500"
                        }`}
                        onClick={() => setDetailTab(item)}
                      >
                        {DETAIL_LABELS[item]}
                      </button>
                    ))}
                  </div>
                  <div className="min-h-0 flex-1 overflow-y-auto pt-2 text-xs text-neutral-300">
                    {detailTab === "summary" ? (
                      <div data-testid="tool-summary" className="space-y-1">
                        <p>{card.summary}</p>
                        {card.detail === null ? null : (
                          <p className="text-neutral-500">{card.detail}</p>
                        )}
                        {card.stat === null ? null : (
                          <p className="text-neutral-500">{card.stat}</p>
                        )}
                        <p className="text-neutral-500">状态：{card.status}</p>
                      </div>
                    ) : null}
                    {detailTab === "payload" ? (
                      <pre className="whitespace-pre-wrap">{JSON.stringify(card.args, null, 2)}</pre>
                    ) : null}
                    {detailTab === "result" ? (
                      <div className="space-y-1">
                        <p className="text-neutral-500">outcome：{card.outcome ?? "（未完成）"}</p>
                        <pre className="whitespace-pre-wrap">{card.resultText ?? "（无内容）"}</pre>
                      </div>
                    ) : null}
                    {detailTab === "timing" ? (
                      <p data-testid="tool-timing">
                        {timingMs === null ? "进行中" : `${(timingMs / 1000).toFixed(1)}s`}
                      </p>
                    ) : null}
                  </div>
                </div>
              )
            ) : null}
          </div>
        </>
      ) : null}
    </aside>
  );
}
