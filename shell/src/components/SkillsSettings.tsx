import { useEffect, useState } from "react";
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

/**
 * 设置里的「技能」页：宿主扫描到的技能、来源路径、启用开关、详情与按路径导入。
 *
 * 独立组件：设置面板只负责把它挂进一个 tabpanel，列表与开关都留在这里，
 * 避免动 `SettingsPanel` 的既有段落（0.1.5 线要改「审批与沙箱」段）。
 * `active` 是「这一页是否被选中」：打开设置不扫盘，切到技能页才拉一次列表，
 * 每次切回来都重新扫描（宿主每次调用都重新扫盘）。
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
  const [archivePath, setArchivePath] = useState("");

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

  return (
    <div className="settings-skills">
      <header className="settings-section-head">
        <h3 className="section-title">技能</h3>
        <p className="section-desc">
          把技能文件夹放进下面任一目录即可被发现，放好后点「重新扫描」：
          用户级 <code>~/.mini-harness/skills/&lt;name&gt;/SKILL.md</code>；项目级从当前目录向上逐级的{" "}
          <code>.mini-harness/skills/&lt;name&gt;/SKILL.md</code> 与{" "}
          <code>.minihns/skills/&lt;name&gt;/SKILL.md</code>。同名技能以更近的项目目录为准，内置层最弱；
          关闭的技能不再进入新会话的上下文。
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
          <input
            data-testid="skill-import-path"
            className="input"
            placeholder="技能包 .zip 的绝对路径"
            value={archivePath}
            onChange={(event) => setArchivePath(event.target.value)}
          />
          <button
            data-testid="skill-import"
            type="button"
            className="btn ghost sm"
            disabled={archivePath.trim() === "" || loading}
            onClick={() => {
              void importSkill(archivePath.trim()).then((ok) => {
                if (ok) setArchivePath("");
              });
            }}
          >
            导入
          </button>
        </div>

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
            还没有发现任何技能：把文件夹放进上面任一目录后点「重新扫描」。
          </p>
        ) : null}

        {error === null ? null : (
          <p data-testid="skills-error" className="text-xs text-red-400">
            {error}
          </p>
        )}
      </div>
    </div>
  );
}
