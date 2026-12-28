import { useState } from "react";
import type { FileChangeSummary } from "../core/files";
import Icon from "./icons";

interface Props {
  /** 本次交互内改过的文件；空集不渲染卡片。 */
  files: readonly FileChangeSummary[];
  onOpen: (path: string) => void;
}

/** 收起态先列前四个，其余折在「全部 N 个文件」后面。 */
const VISIBLE = 4;

/**
 * 回合结束的文件汇总卡片：总增删 + 逐个文件的 +N −N，点一行打开右栏该文件的 diff。
 */
export default function FileSummaryCard({ files, onOpen }: Props) {
  const [expanded, setExpanded] = useState(false);
  if (files.length === 0) return null;
  let added = 0;
  let removed = 0;
  for (const file of files) {
    added += file.added;
    removed += file.removed;
  }
  const shown = expanded ? files : files.slice(0, VISIBLE);
  return (
    <section data-testid="file-summary-card" className="file-summary">
      <header className="file-summary-head">
        <span className="file-summary-mark" aria-hidden="true">
          <Icon name="code" size={14} />
        </span>
        <span className="file-summary-heading">
          <span className="file-summary-title">已编辑 {files.length} 个文件</span>
          <span data-testid="file-summary-total" className="file-summary-delta">
            <span className="add">+{added}</span>
            <span className="del">-{removed}</span>
          </span>
        </span>
      </header>
      <ul className="file-summary-list">
        {shown.map((file) => (
          <li key={file.path}>
            <button
              type="button"
              data-testid="file-summary-row"
              data-path={file.path}
              className="file-summary-row"
              title={`在右栏查看 ${file.path} 的 diff`}
              onClick={() => onOpen(file.path)}
            >
              <span className="file-summary-path">{file.path}</span>
              <span className="file-summary-delta">
                <span className="add">+{file.added}</span>
                <span className="del">-{file.removed}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {files.length > VISIBLE ? (
        <button
          type="button"
          data-testid="file-summary-toggle"
          aria-expanded={expanded}
          className="file-summary-toggle"
          onClick={() => setExpanded((value) => !value)}
        >
          全部 {files.length} 个文件
          <svg
            viewBox="0 0 16 16"
            width="12"
            height="12"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            aria-hidden="true"
            className={expanded ? "rotate-180" : undefined}
          >
            <path d="m4 6 4 4 4-4" />
          </svg>
        </button>
      ) : null}
    </section>
  );
}
