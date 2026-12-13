/** 正文内链：只识别显式 Markdown 链接 `[text](target)`；裸路径不自动链接。 */

export type LinkTarget =
  | { kind: "external"; href: string }
  | { kind: "file"; path: string; line: number | null }
  | { kind: "blocked" };

export type LinkPart =
  | { kind: "text"; text: string }
  | { kind: "link"; label: string; target: LinkTarget; raw: string };

const LINK_PATTERN = /\[([^\]]+)\]\(((?:[^()]|\([^()]*\))+)\)/g;
const BLOCKED_PROTOCOL = /^(?:file|javascript|data|vbscript|blob):/i;
const EXTERNAL_PROTOCOL = /^https?:\/\//i;

/** 把 target 分类：外链、工作区相对路径（可带 `#L<行号>`）、危险协议。 */
export function classifyTarget(target: string): LinkTarget {
  const value = target.trim();
  if (value === "") return { kind: "blocked" };
  if (BLOCKED_PROTOCOL.test(value)) return { kind: "blocked" };
  if (EXTERNAL_PROTOCOL.test(value)) return { kind: "external", href: value };
  const match = /^([^#]+)(?:#L(\d+))?$/.exec(value);
  if (match === null) return { kind: "blocked" };
  const path = match[1].replace(/^\.\//, "");
  const line = match[2] === undefined ? null : Number.parseInt(match[2], 10);
  return { kind: "file", path, line };
}

/** 把一段消息文本切成普通文本与链接片段。 */
export function parseLinks(text: string): LinkPart[] {
  const parts: LinkPart[] = [];
  let cursor = 0;
  for (const match of text.matchAll(LINK_PATTERN)) {
    const index = match.index ?? 0;
    if (index > cursor) parts.push({ kind: "text", text: text.slice(cursor, index) });
    const label = match[1];
    const raw = match[0];
    const target = classifyTarget(match[2]);
    if (target.kind === "blocked") {
      parts.push({ kind: "text", text: raw });
    } else {
      parts.push({ kind: "link", label, target, raw });
    }
    cursor = index + raw.length;
  }
  if (cursor < text.length) parts.push({ kind: "text", text: text.slice(cursor) });
  return parts;
}
