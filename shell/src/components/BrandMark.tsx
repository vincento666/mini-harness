import { useId, type CSSProperties } from "react";

/** 5×5 点阵坐标；几何逐字取自 `docs/prototype-agent-team-schedule-2026-12-24.html`（1643-1645 行）。 */
const COORDS = [-12, -6, 0, 6, 12];
const DOTS = COORDS.flatMap((y) => COORDS.map((x) => [x, y] as const));

interface BrandMarkProps {
  size?: number;
  className?: string;
  title?: string;
}

/** 红点品牌标：25 个 r=2.05 圆点，被 r=13.6 的圆裁切；默认 16.5px。 */
export default function BrandMark({ size = 16.5, className, title }: BrandMarkProps) {
  const clipId = `brand-mark-clip-${useId().replace(/:/g, "")}`;

  return (
    <span
      className={className ? `brand-mark ${className}` : "brand-mark"}
      style={{ "--brand-mark-size": `${size}px` } as CSSProperties}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
    >
      <svg
        viewBox="-13.5 -13.5 27 27"
        width={size}
        height={size}
        focusable="false"
      >
        {title ? <title>{title}</title> : null}
        <defs>
          <clipPath id={clipId}>
            <circle cx="0" cy="0" r="13.6" />
          </clipPath>
        </defs>
        <g clipPath={`url(#${clipId})`} fill="#c87762">
          {DOTS.map(([cx, cy]) => (
            <circle key={`${cx},${cy}`} cx={cx} cy={cy} r="2.05" />
          ))}
        </g>
      </svg>
    </span>
  );
}
