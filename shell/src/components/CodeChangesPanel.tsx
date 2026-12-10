import { useMemo } from "react";
import { deriveFileChanges } from "../core/files";
import { useAppStore } from "../stores/app";

/** 右栏「代码变更」：文件总览 → 单文件完整行级 Diff，顶部常驻 bash 盲区提示。 */
export default function CodeChangesPanel() {
  const records = useAppStore((state) => state.projection.records);
  const selected = useAppStore((state) => state.diffSelection);
  const setDiffSelection = useAppStore((state) => state.setDiffSelection);
  const changes = useMemo(() => deriveFileChanges(records), [records]);

  const currentPath = selected !== null && changes.byPath.has(selected) ? selected : changes.order[0];
  const current = currentPath === undefined ? undefined : changes.byPath.get(currentPath);

  return (
    <section data-testid="code-changes" className="flex min-h-0 flex-1 flex-col gap-2 text-xs">
      <p data-testid="code-changes-blind" className="rounded bg-neutral-900 px-2 py-1 text-neutral-500">
        bash 修改不计入变更统计
      </p>
      {changes.order.length === 0 ? (
        <p data-testid="code-changes-empty" className="text-neutral-600">
          暂无文件变更
        </p>
      ) : (
        <>
          <ul className="space-y-1">
            {changes.order.map((path) => {
              const diff = changes.byPath.get(path);
              if (diff === undefined) return null;
              return (
                <li key={path}>
                  <button
                    type="button"
                    data-testid="change-file"
                    data-path={path}
                    aria-selected={path === currentPath}
                    onClick={() => setDiffSelection(path)}
                    className={`flex w-full items-center justify-between gap-2 rounded px-2 py-1 text-left ${
                      path === currentPath ? "bg-neutral-800 text-neutral-100" : "text-neutral-400"
                    }`}
                  >
                    <span className="truncate">{path}</span>
                    <span className="shrink-0 text-neutral-500">
                      +{diff.added} −{diff.removed}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          {current === undefined ? null : (
            <div className="min-h-0 flex-1 overflow-auto rounded border border-neutral-800 bg-black/20 p-2 font-mono text-xs">
              {current.before === null ? (
                <p data-testid="no-baseline" className="pb-1 text-neutral-500">
                  没有读取基线，无法比较
                </p>
              ) : null}
              {current.truncated ? (
                <p data-testid="diff-truncated" className="pb-1 text-amber-400">
                  Diff 已截断
                </p>
              ) : null}
              {current.rows.map((row, index) => (
                <div
                  key={`${row.type}-${index}`}
                  data-testid="diff-row"
                  data-type={row.type}
                  className={
                    row.type === "add"
                      ? "text-emerald-300"
                      : row.type === "del"
                        ? "text-red-300"
                        : "text-neutral-400"
                  }
                >
                  <span className="select-none pr-2 text-neutral-600">
                    {row.type === "add" ? "+" : row.type === "del" ? "−" : " "}
                  </span>
                  {row.text}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}
