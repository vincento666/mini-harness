import { useMemo, useState } from "react";
import type { EventRecord } from "../core/events";
import { memoryInjections } from "../core/memory";

interface Props {
  records: readonly EventRecord[];
}

function baseName(path: string | null): string {
  if (path === null) return "记忆";
  const parts = path.split(/[\\/]/);
  return parts[parts.length - 1] || "记忆";
}

export default function MemoryBadge({ records }: Props) {
  const scopes = useMemo(() => memoryInjections(records), [records]);
  const [open, setOpen] = useState(false);

  if (scopes.length === 0) return null;

  return (
    <div data-testid="memory-badge" className="text-xs text-neutral-500">
      <button
        type="button"
        data-testid="memory-toggle"
        aria-expanded={open}
        className="flex items-center gap-1 rounded border border-neutral-800 px-2 py-0.5 hover:text-neutral-300"
        onClick={() => setOpen((value) => !value)}
      >
        <span aria-hidden="true">{open ? "▾" : "▸"}</span>
        <span>记忆</span>
        <span data-testid="memory-scopes">{scopes.map((scope) => scope.scope).join(" · ")}</span>
      </button>
      {open ? (
        <ul data-testid="memory-detail" className="mt-1 space-y-1 pl-1">
          {scopes.map((scope) => (
            <li key={scope.scope} data-testid="memory-scope" data-scope={scope.scope}>
              <span className="text-neutral-400">{scope.scope}</span>
              <span className="pl-1 text-neutral-600">
                {scope.kind === "index" ? `${scope.topics.length} 个 topic` : baseName(scope.path)}
              </span>
              {scope.truncated ? (
                <span data-testid="memory-truncated" className="pl-1 text-amber-400">
                  已截断
                </span>
              ) : null}
              {scope.kind === "index" && scope.topics.length > 0 ? (
                <ul className="pl-3">
                  {scope.topics.map((topic) => (
                    <li key={topic} data-testid="memory-topic" className="text-neutral-600">
                      {topic}
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
