import { useEffect, useRef, useState } from "react";
import Dialog from "./Dialog";
import { getSkill } from "../runtime/controller";
import { useAppStore } from "../stores/app";

/** 层名 → 中文；`preset:<id>` 归到「子代理」，其余未知值原样显示。 */
function layerLabel(layer: string): string {
  if (layer === "bundled") return "内置";
  if (layer === "user") return "用户";
  if (layer === "project") return "项目";
  if (layer === "project-shared") return "项目共享";
  if (layer.startsWith("preset:")) return "子代理";
  return layer === "" ? "未知" : layer;
}

type ImportLayer = "user" | "project";

/**
 * 设置里的「技能」页：宿主扫描到的技能、来源路径、启用开关、详情与技能包导入。
 *
 * 导入只收选择器里的文件：字节直接上传，层级与覆盖走请求头，不再要求宿主绝对路径。
 * 冲突由宿主回 409，这里弹确认框让用户选覆盖或取消；成功后重拉列表（宿主是唯一真源）。
 */
export default function SkillsSettings({ active }: { active: boolean }) {
  const skills = useAppStore((state) => state.skills);
  const loading = useAppStore((state) => state.skillsLoading);
  const error = useAppStore((state) => state.skillsError);
  const loadSkills = useAppStore((state) => state.loadSkills);
  const setSkillEnabled = useAppStore((state) => state.setSkillEnabled);
  const importSkill = useAppStore((state) => state.importSkill);
  // 正文按需拉：key 是技能名，值是该技能的正文（或错误文本）。
  const [bodies, setBodies] = useState<Record<string, string>>({});
  const [expanded, setExpanded] = useState<string | null>(null);
  const [layer, setLayer] = useState<ImportLayer>("user");
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [conflict, setConflict] = useState<{
    message: string;
    file: File;
    layer: ImportLayer;
  } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!active) return;
    void loadSkills();
  }, [active, loadSkills]);

  async function toggleDetail(name: string): Promise<void> {
    if (expanded === name) {
      setExpanded(null);
      return;
    }
    setExpanded(name);
    if (bodies[name] !== undefined) return;
    try {
      const detail = await getSkill(name);
      setBodies((current) => ({ ...current, [name]: detail.body }));
    } catch (failure) {
      setBodies((current) => ({
        ...current,
        [name]: failure instanceof Error ? failure.message : String(failure),
      }));
    }
  }

  async function submit(file: File, targetLayer: ImportLayer, overwrite: boolean): Promise<void> {
    setPending(true);
    setNotice(null);
    try {
      const result = await importSkill({ file, layer: targetLayer, overwrite });
      if (result.status === "ok") {
        setNotice({
          kind: "ok",
          text: `已安装「${result.skill.name}」到${layerLabel(result.skill.layer)}级`,
        });
        return;
      }
      if (result.status === "conflict") {
        setConflict({ message: result.message, file, layer: targetLayer });
        return;
      }
      setNotice({ kind: "error", text: result.message });
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="settings-skills">
      <header className="settings-section-head">
        <h3 className="section-title">技能</h3>
        <p data-testid="skills-desc" className="section-desc">
          导入技能包会自动安装到所选层级，也可以手动放入技能目录后重新扫描。
        </p>
      </header>

      <div className="settings-list">
        <div className="settings-card settings-card-head">
          <span data-testid="skills-count" className="settings-card-meta">
            {loading ? "正在扫描…" : `${skills.length} 个技能`}
          </span>
          <button
            data-testid="skills-rescan"
            type="button"
            className="btn ghost sm"
            disabled={loading}
            onClick={() => void loadSkills()}
          >
            重新扫描
          </button>
        </div>

        <div className="settings-card skill-import">
          <span className="settings-card-meta">安装到</span>
          <select
            data-testid="skill-import-layer"
            className="input"
            aria-label="安装层级"
            value={layer}
            disabled={pending}
            onChange={(event) => setLayer(event.target.value === "project" ? "project" : "user")}
          >
            <option value="user">用户级</option>
            <option value="project">项目级</option>
          </select>
          <input
            ref={fileRef}
            data-testid="skill-import-file"
            type="file"
            accept=".zip,.skill"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file !== undefined) void submit(file, layer, false);
            }}
          />
          <button
            data-testid="skill-import"
            type="button"
            className="btn ghost sm"
            disabled={pending}
            onClick={() => fileRef.current?.click()}
          >
            {pending ? "导入中…" : "选择技能包"}
          </button>
        </div>

        {notice === null ? null : (
          <p
            data-testid={notice.kind === "ok" ? "skill-import-notice" : "skill-import-error"}
            className={`text-xs ${notice.kind === "ok" ? "text-fg-secondary" : "text-red-400"}`}
          >
            {notice.text}
          </p>
        )}

        {skills.map((skill) => (
          <div key={skill.name} data-testid="skill-row" className="settings-card skill-row">
            <input
              data-testid="skill-toggle"
              type="checkbox"
              checked={skill.enabled}
              onChange={(event) => void setSkillEnabled(skill.name, event.target.checked)}
            />
            <div className="skill-row-text">
              <div className="skill-row-head">
                <span data-testid="skill-name" className="settings-card-title">
                  {skill.name}
                </span>
                <span data-testid="skill-layer" className="skill-layer">
                  {layerLabel(skill.layer)}
                </span>
                <button
                  data-testid="skill-detail-toggle"
                  type="button"
                  className="btn ghost sm"
                  onClick={() => void toggleDetail(skill.name)}
                >
                  {expanded === skill.name ? "收起" : "详情"}
                </button>
              </div>
              <span data-testid="skill-source" className="settings-card-desc" title={skill.source}>
                {skill.source}
              </span>
              <span className="settings-card-meta">{skill.description}</span>
              {expanded === skill.name ? (
                <pre data-testid="skill-body" className="skill-body">
                  {bodies[skill.name] ?? "正在读取…"}
                </pre>
              ) : null}
            </div>
          </div>
        ))}

        {!loading && skills.length === 0 ? (
          <p data-testid="skills-empty" className="hint">
            还没有发现任何技能：导入一个技能包，或把技能目录放好后点「重新扫描」。
          </p>
        ) : null}

        {error === null ? null : (
          <p data-testid="skills-error" className="text-xs text-red-400">
            {error}
          </p>
        )}
      </div>

      {conflict === null ? null : (
        <Dialog
          labelId="skill-conflict-title"
          testId="skill-conflict"
          onClose={() => setConflict(null)}
        >
          <h2 id="skill-conflict-title" className="text-sm font-medium text-fg">
            同名技能已存在
          </h2>
          <p data-testid="skill-conflict-detail" className="mt-2 text-xs text-fg-secondary">
            {conflict.message}
          </p>
          <div className="mt-3 flex justify-end gap-2">
            <button
              data-testid="skill-conflict-cancel"
              type="button"
              className="btn secondary sm"
              onClick={() => setConflict(null)}
            >
              取消
            </button>
            <button
              data-testid="skill-conflict-ok"
              type="button"
              className="btn secondary sm"
              onClick={() => {
                const pendingConflict = conflict;
                setConflict(null);
                if (pendingConflict !== null) {
                  void submit(pendingConflict.file, pendingConflict.layer, true);
                }
              }}
            >
              覆盖
            </button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
