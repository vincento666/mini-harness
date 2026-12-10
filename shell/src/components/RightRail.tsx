import { useState } from "react";

/** 右栏壳：S0 只有可折叠空态，工具/审批面板留给 S1。 */
export default function RightRail() {
  const [open, setOpen] = useState(true);

  return (
    <aside
      data-testid="right-rail"
      data-collapsed={!open}
      className={`flex shrink-0 flex-col border-l border-neutral-800 bg-neutral-950 p-2 ${
        open ? "w-60" : "w-10"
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
        <p data-testid="right-rail-empty" className="pt-3 text-xs text-neutral-600">
          S0 暂无内容
        </p>
      ) : null}
    </aside>
  );
}
