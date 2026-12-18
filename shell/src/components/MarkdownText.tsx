/** 正文 Markdown 渲染：节点树 → React 节点，永不注入原始标记。 */
import { Fragment, memo, useMemo, type ReactNode } from "react";
import { normalizePath } from "../core/files";
import { parseMarkdown, type Block, type Inline } from "../core/markdown";
import CodeBlock from "./CodeBlock";
import Icon from "./icons";

interface MarkdownTextProps {
  text: string;
  onOpenFile: (path: string, line: number | null) => void;
  /** 本轮已修改的文件：正文里出现同名文件时渲染成可点击链接。 */
  filePaths?: readonly string[];
}

/** 文件路径词：至少带一个点号后缀，具体是否命中由已修改文件集合裁决。 */
const PATH_TOKEN = /[A-Za-z0-9_@.\-]*[A-Za-z0-9_@\-]\.[A-Za-z0-9]+/g;

type FileResolver = (token: string) => string | null;

const HEADING_CLASS: Record<number, string> = {
  1: "mt-8 mb-4 text-lg font-semibold text-fg",
  2: "mt-8 mb-4 text-lg font-semibold text-fg",
  3: "mt-8 mb-4 text-sm font-semibold text-fg",
  4: "my-4 text-sm font-semibold text-fg",
};

const LINK_CLASS =
  "text-sky-400 no-underline hover:underline hover:decoration-dotted hover:underline-offset-[3px] focus-visible:underline focus-visible:decoration-dotted focus-visible:underline-offset-[3px]";

/** 正文里的文件名链接：文件图标 + 蓝字，点开右栏文件。 */
const FILE_LINK_CLASS = `${LINK_CLASS} inline-flex items-baseline gap-1`;

const HEADING_TAG = { 1: "h1", 2: "h2", 3: "h3", 4: "h4" } as const;

/** 纯文本里出现的已修改文件名 → 可点击链接；没命中就保持原文。 */
function linkify(
  text: string,
  index: number,
  resolve: FileResolver | null,
  onOpenFile: (path: string, line: number | null) => void,
): ReactNode {
  if (resolve === null) return <Fragment key={index}>{text}</Fragment>;
  const pattern = new RegExp(PATH_TOKEN.source, "g");
  const nodes: ReactNode[] = [];
  let cursor = 0;
  for (const match of text.matchAll(pattern)) {
    const token = match[0];
    const path = resolve(token);
    if (path === null) continue;
    const at = match.index ?? 0;
    if (at > cursor) nodes.push(text.slice(cursor, at));
    nodes.push(
      <button
        key={`${index}-${at}`}
        type="button"
        data-testid="file-link"
        data-path={path}
        className={FILE_LINK_CLASS}
        onClick={() => onOpenFile(path, null)}
      >
        <Icon name="file" size={12} className="translate-y-[2px]" />
        {token}
      </button>,
    );
    cursor = at + token.length;
  }
  if (cursor === 0) return <Fragment key={index}>{text}</Fragment>;
  if (cursor < text.length) nodes.push(text.slice(cursor));
  return <Fragment key={index}>{nodes}</Fragment>;
}

function renderInline(
  inline: Inline,
  index: number,
  onOpenFile: (path: string, line: number | null) => void,
  resolve: FileResolver | null,
): ReactNode {
  switch (inline.kind) {
    case "text":
      return linkify(inline.text, index, resolve, onOpenFile);
    case "br":
      return <br key={index} />;
    case "strong":
      return <strong key={index}>{inline.children.map((child, at) => renderInline(child, at, onOpenFile, resolve))}</strong>;
    case "em":
      return <em key={index}>{inline.children.map((child, at) => renderInline(child, at, onOpenFile, resolve))}</em>;
    case "del":
      return <del key={index}>{inline.children.map((child, at) => renderInline(child, at, onOpenFile, resolve))}</del>;
    case "code":
      return (
        <code
          key={index}
          className="rounded border-[0.5px] border-line bg-surface-hover px-[5px] font-mono text-code"
        >
          {inline.text}
        </code>
      );
    case "link": {
      const target = inline.target;
      if (target.kind === "external") {
        return (
          <a
            key={index}
            href={target.href}
            target="_blank"
            rel="noopener noreferrer"
            className={LINK_CLASS}
          >
            {inline.label}
          </a>
        );
      }
      if (target.kind === "file") {
        return (
          <button
            key={index}
            type="button"
            data-testid="internal-link"
            data-path={target.path}
            className={FILE_LINK_CLASS}
            onClick={() => onOpenFile(target.path, target.line)}
          >
            <Icon name="file" size={12} className="translate-y-[2px]" />
            {inline.label}
          </button>
        );
      }
      return <Fragment key={index}>{inline.raw}</Fragment>;
    }
  }
}

function renderBlock(
  block: Block,
  onOpenFile: (path: string, line: number | null) => void,
  resolve: FileResolver | null,
): ReactNode {
  switch (block.kind) {
    case "paragraph":
      return (
        <p key={block.offset} className="my-4 leading-relaxed text-fg">
          {block.inlines.map((inline, index) => renderInline(inline, index, onOpenFile, resolve))}
        </p>
      );
    case "heading": {
      const Tag = HEADING_TAG[block.level];
      return (
        <Tag key={block.offset} className={HEADING_CLASS[block.level]}>
          {block.inlines.map((inline, index) => renderInline(inline, index, onOpenFile, resolve))}
        </Tag>
      );
    }
    case "code":
      return <CodeBlock key={block.offset} lang={block.lang} text={block.text} />;
    case "list": {
      const Tag = block.ordered ? "ol" : "ul";
      const listClass = block.ordered
        ? "my-4 list-decimal pl-[18px] [&>li+li]:mt-1.5 text-fg"
        : "my-4 list-disc pl-[18px] [&>li+li]:mt-1.5 text-fg";
      return (
        <Tag key={block.offset} className={listClass}>
          {block.items.map((item, index) => (
            <li key={index}>
              {item.map((inline, at) => renderInline(inline, at, onOpenFile, resolve))}
            </li>
          ))}
        </Tag>
      );
    }
    case "quote":
      return (
        <blockquote key={block.offset} className="mt-4 border-l-2 border-line pl-[14px] text-fg-secondary">
          {block.blocks.map((child) => renderBlock(child, onOpenFile, resolve))}
        </blockquote>
      );
    case "table":
      return (
        <table key={block.offset} className="my-3 w-full border-collapse text-sm text-fg">
          <thead>
            <tr>
              {block.head.map((cell, index) => (
                <th key={index} className="border-b border-line px-2 py-1 text-left font-medium">
                  {cell.map((inline, at) => renderInline(inline, at, onOpenFile, resolve))}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row, index) => (
              <tr key={index}>
                {row.map((cell, at) => (
                  <td key={at} className="border-b border-line px-2 py-1">
                    {cell.map((inline, at2) => renderInline(inline, at2, onOpenFile, resolve))}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      );
    case "hr":
      return <hr key={block.offset} className="my-8 h-[0.5px] border-0 bg-line" />;
  }
}

export default memo(function MarkdownText({ text, onOpenFile, filePaths }: MarkdownTextProps) {
  const parsed = useMemo(() => {
    try {
      return { blocks: parseMarkdown(text) };
    } catch {
      return { blocks: null };
    }
  }, [text]);

  // 已修改文件的全路径与「正文里只写 basename」两种写法都认；不做模糊匹配。
  const resolve = useMemo<FileResolver | null>(() => {
    if (filePaths === undefined || filePaths.length === 0) return null;
    const exact = new Set(filePaths.map((path) => normalizePath(path)));
    return (token: string) => {
      const path = normalizePath(token);
      if (exact.has(path)) return path;
      const suffix = `/${path}`;
      for (const candidate of exact) {
        if (candidate.endsWith(suffix)) return candidate;
      }
      return null;
    };
  }, [filePaths]);

  if (parsed.blocks === null) {
    return <div className="whitespace-pre-wrap">{text}</div>;
  }
  return (
    <div data-testid="markdown-body" className="text-sm">
      {parsed.blocks.map((block) => renderBlock(block, onOpenFile, resolve))}
    </div>
  );
});
