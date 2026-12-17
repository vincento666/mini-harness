import { useEffect } from "react";
import { useAppStore } from "../stores/app";

/**
 * 设置里的「技能」页：宿主扫描到的技能、来源路径与启用开关。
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

  useEffect(() => {
    if (!active) return;
    void loadSkills();
  }, [active, loadSkills]);

  return (
    <div className="settings-skills">
      <header className="settings-section-head">
        <h3 className="section-title">技能</h3>
        <p className="section-desc">
          把技能文件夹放进下面任一目录即可被发现，放好后点「重新扫描」：
          用户级 <code>~/.mini-harness/skills/&lt;name&gt;/SKILL.md</code>；项目级从当前目录向上逐级的{" "}
          <code>.mini-harness/skills/&lt;name&gt;/SKILL.md</code> 与{" "}
          <code>.minihns/skills/&lt;name&gt;/SKILL.md</code>。同名技能以更近的项目目录为准；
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

        {skills.map((skill) => (
          <label key={skill.name} data-testid="skill-row" className="settings-card skill-row">
            <input
              data-testid="skill-toggle"
              type="checkbox"
              checked={skill.enabled}
              onChange={(event) => void setSkillEnabled(skill.name, event.target.checked)}
            />
            <span className="skill-row-text">
              <span data-testid="skill-name" className="settings-card-title">
                {skill.name}
              </span>
              <span data-testid="skill-source" className="settings-card-desc" title={skill.source}>
                {skill.source}
              </span>
              <span className="settings-card-meta">{skill.description}</span>
            </span>
          </label>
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
