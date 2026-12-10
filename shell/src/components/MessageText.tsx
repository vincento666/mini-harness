import { parseLinks, type LinkPart } from "../core/links";

interface MessageTextProps {
  text: string;
  onOpenFile: (path: string, line: number | null) => void;
}

function renderPart(
  part: LinkPart,
  index: number,
  onOpenFile: (path: string, line: number | null) => void,
) {
  if (part.kind === "text") return <span key={index}>{part.text}</span>;
  if (part.target.kind === "external") {
    return (
      <a
        key={index}
        href={part.target.href}
        target="_blank"
        rel="noopener noreferrer"
        className="text-sky-400 underline"
      >
        {part.label}
      </a>
    );
  }
  if (part.target.kind === "file") {
    const target = part.target;
    return (
      <button
        key={index}
        type="button"
        data-testid="internal-link"
        data-path={target.path}
        className="text-sky-400 underline"
        onClick={() => onOpenFile(target.path, target.line)}
      >
        {part.label}
      </button>
    );
  }
  return <span key={index}>{part.raw}</span>;
}

/** 消息正文的内链渲染：只处理显式 Markdown 链接，裸路径保持文本。 */
export default function MessageText({ text, onOpenFile }: MessageTextProps) {
  const parts = parseLinks(text);
  return (
    <>
      {parts.map((part, index) => renderPart(part, index, onOpenFile))}
    </>
  );
}
