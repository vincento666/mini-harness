/** 正文 Markdown 渲染：节点树 → React 节点，永不注入原始标记。 */
import { Fragment, memo, useMemo, type ReactNode } from "react";
import { parseMarkdown, type Block, type Inline } from "../core/markdown";
import CodeBlock from "./CodeBlock";

interface MarkdownTextProps {
  text: string;
  onOpenFile: (path: string, line: number | null) => void;
}

const HEADING_CLASS: Record<number, string> = {
  1: "mt-8 mb-4 text-lg font-semibold text-fg",
  2: "mt-8 mb-4 text-lg font-semibold text-fg",
  3: "mt-8 mb-4 text-sm font-semibold text-fg",
  4: "my-4 text-sm font-semibold text-fg",
};

const LINK_CLASS =
  "text-sky-400 no-underline hover:underline hover:decoration-dotted hover:underline-offset-[3px] focus-visible:underline focus-visible:decoration-dotted focus-visible:underline-offset-[3px]";

const HEADING_TAG = { 1: "h1", 2: "h2", 3: "h3", 4: "h4" } as const;

function renderInline(
  inline: Inline,
  index: number,
  onOpenFile: (path: string, line: number | null) => void,
): ReactNode {
  switch (inline.kind) {
    case "text":
      return <Fragment key={index}>{inline.text}</Fragment>;
    case "br":
      return <br key={index} />;
    case "strong":
      return <strong key={index}>{inline.children.map((child, at) => renderInline(child, at, onOpenFile))}</strong>;
    case "em":
      return <em key={index}>{inline.children.map((child, at) => renderInline(child, at, onOpenFile))}</em>;
    case "del":
      return <del key={index}>{inline.children.map((child, at) => renderInline(child, at, onOpenFile))}</del>;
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
            className={LINK_CLASS}
            onClick={() => onOpenFile(target.path, target.line)}
          >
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
): ReactNode {
  switch (block.kind) {
    case "paragraph":
      return (
        <p key={block.offset} className="my-4 leading-relaxed text-fg">
          {block.inlines.map((inline, index) => renderInline(inline, index, onOpenFile))}
        </p>
      );
    case "heading": {
      const Tag = HEADING_TAG[block.level];
      return (
        <Tag key={block.offset} className={HEADING_CLASS[block.level]}>
          {block.inlines.map((inline, index) => renderInline(inline, index, onOpenFile))}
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
              {item.map((inline, at) => renderInline(inline, at, onOpenFile))}
            </li>
          ))}
        </Tag>
      );
    }
    case "quote":
      return (
        <blockquote key={block.offset} className="mt-4 border-l-2 border-line pl-[14px] text-fg-secondary">
          {block.blocks.map((child) => renderBlock(child, onOpenFile))}
        </blockquote>
      );
    case "table":
      return (
        <table key={block.offset} className="my-3 w-full border-collapse text-sm text-fg">
          <thead>
            <tr>
              {block.head.map((cell, index) => (
                <th key={index} className="border-b border-line px-2 py-1 text-left font-medium">
                  {cell.map((inline, at) => renderInline(inline, at, onOpenFile))}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row, index) => (
              <tr key={index}>
                {row.map((cell, at) => (
                  <td key={at} className="border-b border-line px-2 py-1">
                    {cell.map((inline, at2) => renderInline(inline, at2, onOpenFile))}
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

export default memo(function MarkdownText({ text, onOpenFile }: MarkdownTextProps) {
  const parsed = useMemo(() => {
    try {
      return { blocks: parseMarkdown(text) };
    } catch {
      return { blocks: null };
    }
  }, [text]);

  if (parsed.blocks === null) {
    return <div className="whitespace-pre-wrap">{text}</div>;
  }
  return (
    <div data-testid="markdown-body" className="text-sm">
      {parsed.blocks.map((block) => renderBlock(block, onOpenFile))}
    </div>
  );
});
