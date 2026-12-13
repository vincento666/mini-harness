import { useState, type FormEvent } from "react";
import { normalizePath, type Preset } from "../core/workspaces";
import { useAppStore } from "../stores/app";

const PRESETS: Array<[Preset, string]> = [
  ["standard", "标准"],
  ["readonly", "只读"],
  ["full", "完全访问"],
];

interface Props {
  /** 建成（或复用）后回报工作区 id，供调用方切换目标。 */
  onCreated?: (workspaceId: string) => void;
}

export default function NewWorkspacePanel({ onCreated }: Props) {
  const workspaces = useAppStore((state) => state.workspaceState.workspaces);
  const profiles = useAppStore((state) => state.settings.profiles);
  const createWorkspace = useAppStore((state) => state.createWorkspace);

  const [path, setPath] = useState("");
  const [title, setTitle] = useState("");
  const [preset, setPreset] = useState<Preset>("standard");
  const [profile, setProfile] = useState("");
  const [error, setError] = useState<string | null>(null);

  const known = [
    ...new Set(workspaces.map((item) => normalizePath(item.path) ?? item.path)),
  ];
  const normalized = normalizePath(path);
  const duplicate =
    normalized !== null && workspaces.some((item) => normalizePath(item.path) === normalized);

  function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (normalized === null) {
      setError("必须是绝对路径");
      return;
    }
    const id = createWorkspace({
      path: normalized,
      title: title.trim(),
      defaults: { preset, ...(profile === "" ? {} : { profile }) },
    });
    setPath("");
    setTitle("");
    onCreated?.(id);
  }

  return (
    <form
      data-testid="new-workspace-panel"
      className="space-y-2 rounded border border-neutral-800 bg-neutral-900/40 p-2"
      onSubmit={submit}
    >
      <h3 className="text-xs font-medium text-neutral-300">新建工作区</h3>

      {known.length > 0 ? (
        <label className="block space-y-1">
          <span className="text-xs text-neutral-400">已知工作区</span>
          <select
            data-testid="new-workspace-known"
            className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-xs"
            value={known.includes(path) ? path : ""}
            onChange={(event) => setPath(event.target.value)}
          >
            <option value="">手动输入</option>
            {known.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      <label className="block space-y-1">
        <span className="text-xs text-neutral-400">绝对路径</span>
        <input
          data-testid="new-workspace-path"
          className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-xs"
          value={path}
          placeholder="/path/to/project"
          onChange={(event) => setPath(event.target.value)}
        />
      </label>
      <label className="block space-y-1">
        <span className="text-xs text-neutral-400">标题</span>
        <input
          data-testid="new-workspace-title"
          className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-xs"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
      </label>

      <div className="flex gap-1">
        {PRESETS.map(([value, label]) => (
          <button
            key={value}
            data-testid={`new-workspace-preset-${value}`}
            data-active={preset === value}
            type="button"
            className={`rounded border px-2 py-1 text-xs ${
              preset === value
                ? "border-neutral-400 text-neutral-100"
                : "border-neutral-700 text-neutral-400"
            }`}
            onClick={() => setPreset(value)}
          >
            {label}
          </button>
        ))}
      </div>

      {profiles.length > 0 ? (
        <label className="block space-y-1">
          <span className="text-xs text-neutral-400">档案（可选）</span>
          <select
            data-testid="new-workspace-profile"
            className="w-full rounded border border-neutral-700 bg-neutral-950 px-2 py-1 text-xs"
            value={profile}
            onChange={(event) => setProfile(event.target.value)}
          >
            <option value="">跟随全局默认</option>
            {profiles.map((item) => (
              <option key={item.name} value={item.name}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      {duplicate ? (
        <p data-testid="new-workspace-duplicate" className="text-xs text-amber-400">
          已存在，将复用该工作区
        </p>
      ) : null}
      {error === null ? null : (
        <p data-testid="new-workspace-error" className="text-xs text-red-400">
          {error}
        </p>
      )}

      <button
        data-testid="new-workspace-submit"
        type="submit"
        className="rounded border border-neutral-700 px-2 py-1 text-xs text-neutral-200"
      >
        建工作区
      </button>
    </form>
  );
}
