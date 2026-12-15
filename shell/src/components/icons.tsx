/** 16px 线性图标集：只吃 currentColor，不参与扫光，不引入动效。 */
import type { ReactElement, SVGProps } from "react";

export type IconName =
  | "send"
  | "stop"
  | "copy"
  | "check"
  | "source"
  | "chevron"
  | "panel-right"
  | "close"
  | "plus"
  | "more"
  | "folder"
  | "model"
  | "shield"
  | "edit"
  | "unlock"
  | "gear"
  | "folder-plus";

interface IconProps {
  name: IconName;
  size?: number;
  className?: string;
}

const PATHS: Record<IconName, ReactElement> = {
  send: <path d="M2.5 8h9M8.5 4.5 12 8l-3.5 3.5" />,
  stop: <rect x="4.5" y="4.5" width="7" height="7" rx="1" />,
  copy: (
    <>
      <rect x="5.5" y="5.5" width="7" height="7" rx="1.5" />
      <path d="M10.5 3.5h-6a1 1 0 0 0-1 1v6" />
    </>
  ),
  check: <path d="m3.5 8.5 3 3 6-6.5" />,
  source: (
    <>
      <path d="M5 11 11 5" />
      <path d="M6 5h5v5" />
    </>
  ),
  chevron: <path d="m6 3.5 4.5 4.5L6 12.5" />,
  "panel-right": (
    <>
      <rect x="2.5" y="3.5" width="11" height="9" rx="1.5" />
      <path d="M9.5 3.5v9" />
    </>
  ),
  close: <path d="M4 4l8 8M12 4l-8 8" />,
  plus: <path d="M8 3v10M3 8h10" />,
  more: (
    <>
      <circle cx="4" cy="8" r="0.6" fill="currentColor" />
      <circle cx="8" cy="8" r="0.6" fill="currentColor" />
      <circle cx="12" cy="8" r="0.6" fill="currentColor" />
    </>
  ),
  folder: <path d="M2.5 4.5h4l1.5 1.5h5.5v6h-11z" />,
  model: (
    <>
      <rect x="2.5" y="4.5" width="11" height="7" rx="1.5" />
      <path d="M5.5 8h1.5M9 8h1.5" />
    </>
  ),
  // 权限三档：盾牌（只读）、铅笔（工作区可写）、开锁（完全访问）。
  shield: (
    <>
      <path d="M8 2.5 13 4.5v3.5c0 3-2.2 4.6-5 5.5-2.8-.9-5-2.5-5-5.5V4.5z" />
      <path d="m6 8 1.5 1.5L10.5 6.5" />
    </>
  ),
  edit: (
    <>
      <path d="M9.5 3.5 12.5 6.5 6 13H3v-3z" />
      <path d="M8.5 4.5 11.5 7.5" />
    </>
  ),
  unlock: (
    <>
      <rect x="3.5" y="7.5" width="9" height="6" rx="1.5" />
      <path d="M5.5 7.5V5a2.5 2.5 0 0 1 4.9-.8" />
    </>
  ),
  gear: (
    <>
      <circle cx="8" cy="8" r="2" />
      <path d="M8 1.8v1.4M8 12.8v1.4M1.8 8h1.4M12.8 8h1.4M3.6 3.6l1 1M11.4 11.4l1 1M12.4 3.6l-1 1M4.6 11.4l-1 1" />
    </>
  ),
  "folder-plus": (
    <>
      <path d="M2.5 4.5h4l1.5 1.5h5.5v6h-11z" />
      <path d="M8 8.5v3M6.5 10h3" />
    </>
  ),
};

export default function Icon({ name, size = 16, className }: IconProps) {
  const props: SVGProps<SVGSVGElement> = {
    width: size,
    height: size,
    viewBox: "0 0 16 16",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.5,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
    focusable: "false",
    className,
  };
  return <svg {...props}>{PATHS[name]}</svg>;
}
