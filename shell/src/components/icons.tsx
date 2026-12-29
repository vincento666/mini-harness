/** 16px 线性图标集：只吃 currentColor，不参与扫光，不引入动效。 */
import type { ReactElement, SVGProps } from "react";

export type IconName =
  | "send"
  | "arrow-up"
  | "arrow-down"
  | "stop"
  | "copy"
  | "check"
  | "source"
  | "chevron"
  | "panel-right"
  | "panel-left"
  | "close"
  | "plus"
  | "more"
  | "folder"
  | "model"
  | "shield"
  | "edit"
  | "unlock"
  | "gear"
  | "search"
  | "brain"
  | "terminal"
  | "file"
  | "folder-plus"
  | "folder-tree"
  | "sliders"
  | "list"
  | "sort"
  | "archive"
  | "clock"
  | "timer"
  | "database"
  | "history"
  | "code"
  | "cal";

interface IconProps {
  name: IconName;
  size?: number;
  className?: string;
}

const PATHS: Record<IconName, ReactElement> = {
  send: <path d="M2.5 8h9M8.5 4.5 12 8l-3.5 3.5" />,
  // composer 发送：向上（dsh 的发送键是上箭头，不是右箭头）。
  "arrow-up": <path d="M8 12.5v-9M4.5 7 8 3.5 11.5 7" />,
  // 「回到最新」：向下（回到底部）。
  "arrow-down": <path d="M8 3.5v9M4.5 9 8 12.5 11.5 9" />,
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
  "panel-left": (
    <>
      <rect x="2.5" y="3.5" width="11" height="9" rx="1.5" />
      <path d="M6.5 3.5v9" />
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
  // 模型服务：大脑（左右两半，中线断开）。
  brain: (
    <>
      <path d="M7.2 3.2a2.2 2.2 0 0 0-3.6 1.2 2 2 0 0 0-1.4 3.2A2 2 0 0 0 4 11.2a2 2 0 0 0 3.2 1.1V3.2z" />
      <path d="M8.8 3.2a2.2 2.2 0 0 1 3.6 1.2 2 2 0 0 1 1.4 3.2 2 2 0 0 1-1.8 3.6 2 2 0 0 1-3.2 1.1V3.2z" />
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
      <path d="M12.25 6.86 L14.12 7.03 L14.12 8.97 L12.25 9.14 L11.81 10.20 L13.02 11.64 L11.64 13.02 L10.20 11.81 L9.14 12.25 L8.97 14.12 L7.03 14.12 L6.86 12.25 L5.80 11.81 L4.36 13.02 L2.98 11.64 L4.19 10.20 L3.75 9.14 L1.88 8.97 L1.88 7.03 L3.75 6.86 L4.19 5.80 L2.98 4.36 L4.36 2.98 L5.80 4.19 L6.86 3.75 L7.03 1.88 L8.97 1.88 L9.14 3.75 L10.20 4.19 L11.64 2.98 L13.02 4.36 L11.81 5.80 Z" />
      <circle cx="8" cy="8" r="2" />
    </>
  ),
  "folder-plus": (
    <>
      <path d="M2.5 4.5h4l1.5 1.5h5.5v6h-11z" />
      <path d="M8 8.5v3M6.5 10h3" />
    </>
  ),
  search: (
    <>
      <circle cx="7" cy="7" r="4" />
      <path d="m10 10 3.5 3.5" />
    </>
  ),
  // 过程行：命令（终端窗口 + 提示符）与读取（带折角的文件）。
  terminal: (
    <>
      <rect x="2" y="3" width="12" height="10" rx="2" />
      <path d="m5 6.5 2 1.5-2 1.5" />
      <path d="M8.5 9.5h3" />
    </>
  ),
  file: (
    <>
      <path d="M4 2.5h4.5L12 6v7.5H4z" />
      <path d="M8.5 2.5V6H12" />
    </>
  ),
  // 视图菜单：工作区树（主干 + 两个节点）。
  "folder-tree": (
    <>
      <path d="M3.5 3v9.5M3.5 6h3.5M3.5 10.5h3.5" />
      <rect x="7.5" y="4.3" width="5.5" height="3.4" rx="1" />
      <rect x="7.5" y="8.8" width="5.5" height="3.4" rx="1" />
    </>
  ),
  list: <path d="M3 4.5h10M3 8h10M3 11.5h10" />,
  // 视图选项：三条滑杆。
  sliders: (
    <>
      <path d="M2.5 4h11M2.5 8h11M2.5 12h11" />
      <circle cx="5.5" cy="4" r="1.4" />
      <circle cx="10.5" cy="8" r="1.4" />
      <circle cx="6.5" cy="12" r="1.4" />
    </>
  ),
  // 手动排序：上下两枚箭头。
  sort: (
    <>
      <path d="M5.5 3.5v9M3.2 6 5.5 3.6 7.8 6" />
      <path d="M10.5 12.5v-9M8.2 10 10.5 12.4 12.8 10" />
    </>
  ),
  archive: (
    <>
      <rect x="2.5" y="3.5" width="11" height="3" rx="1" />
      <path d="M3.5 6.5v6h9v-6" />
      <path d="M6.5 9.5h3" />
    </>
  ),
  clock: (
    <>
      <circle cx="8" cy="8" r="5.5" />
      <path d="M8 4.8V8l2.2 1.4" />
    </>
  ),
  // 底部统计：TTFT（请求到首块）的秒表。
  timer: (
    <>
      <circle cx="8" cy="9" r="4.6" />
      <path d="M8 6.6V9l1.7 1.1" />
      <path d="M6.4 2.6h3.2" />
    </>
  ),
  // 底部统计：token 总量（数据库柱）。
  database: (
    <>
      <ellipse cx="8" cy="4" rx="4.5" ry="1.7" />
      <path d="M3.5 4v8c0 .94 2.02 1.7 4.5 1.7s4.5-.76 4.5-1.7V4" />
      <path d="M3.5 8c0 .94 2.02 1.7 4.5 1.7s4.5-.76 4.5-1.7" />
    </>
  ),
  // 文件汇总卡片：代码括号。
  code: <path d="m6 4.5-3.5 3.5L6 11.5M10 4.5 13.5 8 10 11.5" />,
  // 筛选会话「全部对话」：带回溯箭头的时钟。
  history: (
    <>
      <path d="M3.2 8a4.9 4.9 0 1 0 1.5-3.5" />
      <path d="M3 2.6v2.7h2.7" />
      <path d="M8 5.2v3.2l2.1 1.3" />
    </>
  ),
  cal: (<><rect x="2.5" y="3.5" width="11" height="9.5" rx="1.5" /><path d="M2.5 6.5h11M5.5 2.5v2M10.5 2.5v2" /></>),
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
