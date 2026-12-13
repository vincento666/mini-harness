/** 正文里的围栏代码块：语言标签 + 复制；超过 400 行折叠；横向滚动不换行。 */
import { useState } from "react";
import IconButton from "./IconButton";

const LINE_LIMIT = 400;

interface CodeBlockProps {
  lang: string | null;
  text: string;
}

export default function CodeBlock({ lang, text }: CodeBlockProps) {
  const trimmed = text.endsWith("\n") ? text.slice(0, -1) : text;
  const lines = trimmed === "" ? [] : trimmed.split("\n");
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const folded = lines.length > LINE_LIMIT && !expanded;
  const shown = folded ? lines.slice(0, LINE_LIMIT).join("\n") : trimmed;

  const copy = () => {
    void Promise.resolve(navigator.clipboard?.writeText(trimmed)).then(() => setCopied(true));
  };

  return (
    <div
      data-testid="code-block"
      data-lang={lang ?? ""}
      className="my-3 overflow-hidden rounded-md bg-surface-raised"
    >
      <div className="flex items-center justify-between gap-2 px-3 py-1">
        <span data-testid="code-lang" className="font-mono text-[11px] text-fg-muted">
          {lang ?? "text"}
        </span>
        <IconButton
          dense
          testId="code-copy"
          label={copied ? "已复制" : "复制代码"}
          icon={copied ? "check" : "copy"}
          onClick={copy}
        />
      </div>
      <pre
        data-testid="code-body"
        style={{ whiteSpace: "pre" }}
        className="overflow-x-auto px-3 pb-3 font-mono text-[12px] leading-[18px] text-fg"
      >
        <code>{shown}</code>
      </pre>
      {folded ? (
        <button
          type="button"
          data-testid="code-expand"
          className="px-3 pb-2 text-xs text-fg-muted hover:text-fg"
          onClick={() => setExpanded(true)}
        >
          显示全部（共 {lines.length} 行）
        </button>
      ) : null}
      {copied ? (
        <span
          data-testid="copy-feedback"
          aria-hidden="true"
          className="copy-feedback"
          onAnimationEnd={() => setCopied(false)}
        />
      ) : null}
    </div>
  );
}
