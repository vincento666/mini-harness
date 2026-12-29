import { useAppStore } from "../stores/app";
import Icon from "./icons";

interface ArtifactCardProps {
  path: string;
  title: string;
}

/** 交付物卡片：跟在回合总结正文末尾（UAT-B12b），点击开右栏「工件」页。 */
export default function ArtifactCard({ path, title }: ArtifactCardProps) {
  const openRightRail = useAppStore((state) => state.openRightRail);
  const setActiveArtifact = useAppStore((state) => state.setActiveArtifact);

  return (
    <button
      type="button"
      data-testid="artifact-card"
      data-path={path}
      onClick={() => {
        setActiveArtifact({ path, title });
        openRightRail("artifact");
      }}
      className="artifact-card"
    >
      <span className="artifact-icon" aria-hidden="true">
        <Icon name="file" size={18} />
      </span>
      <span className="artifact-main">
        <span className="artifact-title">{title}</span>
        <span className="artifact-path">{path}</span>
      </span>
      <span className="artifact-open" aria-hidden="true">
        查看
      </span>
    </button>
  );
}
