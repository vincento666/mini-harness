import { useId } from "react";

/** 木棉点阵的六段轮廓，逐字取自 `docs/kapok-dot-icon.svg`（测试逐字比对）。 */
const SEGMENTS = [
  "M60,10 Q59,9 57,9 Q55,9 53.5,11 Q52,13 52.5,14.5 Q53,16 54.5,17.5 Q56,19 56,21.5 Q56,24 54,25 Q52,26 51.5,27.5 Q51,29 54,32.5 Q57,36 60,32.5 Q63,29 63,28 Q63,27 61,26 Q59,25 58,23.5 Q57,22 57.5,20.5 Q58,19 59.5,17.5 Q61,16 61,13.5 Q61,11 60,10 Z",
  "M43,13 Q41,13 39.5,15.5 Q38,18 40,20.5 Q42,23 42,25.5 Q42,28 40.5,28.5 Q39,29 39,29.5 Q39,30 42,32.5 Q45,35 46.5,39 Q48,43 48,56.5 Q48,70 48.5,70 Q49,70 50,68 Q51,66 53.5,63.5 Q56,61 56,53 Q56,45 55.5,44.5 Q55,44 55,41.5 Q55,39 54,37 Q53,35 50.5,32.5 Q48,30 46.5,29.5 Q45,29 44,27.5 Q43,26 43,25 Q43,24 45,22 Q47,20 47,17.5 Q47,15 46,14 Q45,13 43,13 Z",
  "M74.5,14.5 Q73,13 71,13 Q69,13 68,14 Q67,15 67,17.5 Q67,20 69,22 Q71,24 71,25.5 Q71,27 68.5,28.5 Q66,30 63.5,32.5 Q61,35 59.5,39 Q58,43 58,52.5 Q58,62 62,66.5 Q66,71 66,56.5 Q66,42 67.5,38.5 Q69,35 72,32.5 Q75,30 75,29.5 Q75,29 73.5,28.5 Q72,28 72,25.5 Q72,23 74,21 Q76,19 76,17.5 Q76,16 74.5,14.5 Z",
  "M24,32 Q22,33 20,36.5 Q18,40 18.5,43 Q19,46 21,47.5 Q23,49 25.5,48.5 Q28,48 29.5,46 Q31,44 30.5,41.5 Q30,39 31.5,38.5 Q33,38 35,40.5 Q37,43 37,54 Q37,65 41,66.5 Q45,68 45,55.5 Q45,43 43.5,39.5 Q42,36 39,33.5 Q36,31 31,31 Q26,31 24,32 Z",
  "M94,36 Q92,33 90,32 Q88,31 83,31 Q78,31 75,33.5 Q72,36 70.5,40 Q69,44 69,55.5 Q69,67 69.5,67.5 Q70,68 73.5,66.5 Q77,65 77,54 Q77,43 79,40.5 Q81,38 82.5,38.5 Q84,39 83.5,39.5 Q83,40 83,42.5 Q83,45 85.5,47 Q88,49 89.5,49 Q91,49 93.5,47 Q96,45 96,42 Q96,39 94,36 Z",
  "M76.5,72.5 Q77,69 75.5,69 Q74,69 69.5,72 Q65,75 63,71.5 Q61,68 59,66.5 Q57,65 54,68 Q51,71 51,72 Q51,73 50,74 Q49,75 44.5,72 Q40,69 38.5,69 Q37,69 37,71 Q37,73 38.5,76.5 Q40,80 43,83 Q46,86 48.5,87 Q51,88 57,88 Q63,88 65.5,87 Q68,86 71,83 Q74,80 75,78 Q76,76 76.5,72.5 Z",
];

interface KapokIconProps {
  running: boolean;
  className?: string;
}

/**
 * 点阵木棉：静态层 35%，运行中另叠 85% 高亮层并用 `.kapok-sweep` 遮罩扫光。
 * 根节点整层 aria-hidden——图标只是标题的装饰。
 */
export default function KapokIcon({ running, className = "" }: KapokIconProps) {
  const uid = useId().replace(/:/g, "");
  const dotsId = `kapok-dots-${uid}`;
  const clipId = `kapok-clip-${uid}`;
  return (
    <span
      data-testid="kapok-icon"
      data-running={running}
      aria-hidden="true"
      className={`size-4 shrink-0 text-fg-muted ${className}`}
    >
      <svg viewBox="0 0 106 102" width="16" height="16" className="size-full">
        <defs>
          <pattern id={dotsId} width="5" height="5" patternUnits="userSpaceOnUse">
            <circle cx="2.5" cy="2.5" r="2.1" fill="currentColor" />
          </pattern>
          <clipPath id={clipId} clipPathUnits="userSpaceOnUse">
            {SEGMENTS.map((d) => (
              <path key={d} d={d} />
            ))}
          </clipPath>
        </defs>
        <g opacity="0.35">
          <rect width="106" height="102" fill={`url(#${dotsId})`} clipPath={`url(#${clipId})`} />
        </g>
        {running ? (
          <g data-testid="kapok-sweep" className="kapok-sweep" opacity="0.85">
            <rect width="106" height="102" fill={`url(#${dotsId})`} clipPath={`url(#${clipId})`} />
          </g>
        ) : null}
      </svg>
    </span>
  );
}
