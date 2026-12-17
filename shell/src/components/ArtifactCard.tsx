import { useAppStore } from "../stores/app";

interface ArtifactCardProps {
  path: string;
  title: string;
}

/** `present/artifact` 的内联卡：点击展开右栏并切到「工件」页。 */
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
      className="flex w-full flex-col items-start gap-1 rounded border border-line-strong bg-surface-raised px-3 py-2 text-left text-xs hover:border-neutral-500"
    >
      <span className="font-medium text-neutral-200">{title}</span>
      <span className="text-neutral-500">{path}</span>
    </button>
  );
}
