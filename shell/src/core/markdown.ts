/** 正文 Markdown 子集：纯函数解析成节点树，不碰 DOM、不引入依赖。 */
import { classifyTarget, type LinkTarget } from "./links";

export type Inline =
  | { kind: "text"; text: string }
  | { kind: "strong"; children: Inline[] }
  | { kind: "em"; children: Inline[] }
  | { kind: "del"; children: Inline[] }
  | { kind: "code"; text: string }
  | { kind: "link"; label: string; target: LinkTarget; raw: string }
  | { kind: "br" };

export type Block =
  | { kind: "paragraph"; offset: number; inlines: Inline[] }
  | { kind: "heading"; offset: number; level: 1 | 2 | 3 | 4; inlines: Inline[] }
  | { kind: "code"; offset: number; lang: string | null; text: string; closed: boolean }
  | { kind: "list"; offset: number; ordered: boolean; items: Inline[][] }
  | { kind: "quote"; offset: number; blocks: Block[] }
  | { kind: "table"; offset: number; head: Inline[][]; rows: Inline[][][] }
  | { kind: "hr"; offset: number };

interface SourceLine {
  text: string;
  offset: number;
}

const FENCE = /^(```|~~~)(.*)$/;
const HEADING = /^(#{1,6})\s+(.*)$/;
const RULE = /^(?:-{3,}|\*{3,}|_{3,})$/;
const LIST_ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const LINK = /^\[([^\]]+)\]\(((?:[^()]|\([^()]*\))+)\)/;
const SEPARATOR_CELL = /^:?-{1,}:?$/;

function splitLines(text: string, base: number): SourceLine[] {
  const lines: SourceLine[] = [];
  let cursor = 0;
  for (const piece of text.split("\n")) {
    lines.push({ text: piece, offset: base + cursor });
    cursor += piece.length + 1;
  }
  return lines;
}

export function parseMarkdown(text: string): Block[] {
  const normalized = text.replace(/\r\n?/g, "\n");
  return parseBlocks(splitLines(normalized, 0));
}

function isTableStart(line: SourceLine, next: SourceLine | undefined): boolean {
  if (next === undefined) return false;
  if (!line.text.includes("|")) return false;
  const cells = splitRow(next.text);
  return cells.length > 1 && cells.every((cell) => SEPARATOR_CELL.test(cell));
}

function isBlockStart(line: SourceLine, next: SourceLine | undefined): boolean {
  const trimmed = line.text.trim();
  if (trimmed === "") return true;
  if (FENCE.test(line.text.trimStart())) return true;
  if (HEADING.test(trimmed)) return true;
  if (RULE.test(trimmed)) return true;
  if (trimmed.startsWith(">")) return true;
  if (LIST_ITEM.test(line.text)) return true;
  return isTableStart(line, next);
}

function parseBlocks(lines: SourceLine[]): Block[] {
  const blocks: Block[] = [];
  let index = 0;
  while (index < lines.length) {
    const line = lines[index];
    const trimmed = line.text.trim();
    if (trimmed === "") {
      index += 1;
      continue;
    }

    const fence = FENCE.exec(line.text.trimStart());
    if (fence !== null) {
      const marker = fence[1];
      const info = fence[2].trim();
      const lang = info === "" ? null : (info.split(/\s+/)[0] ?? null);
      const body: string[] = [];
      let closed = false;
      let cursor = index + 1;
      for (; cursor < lines.length; cursor += 1) {
        const candidate = lines[cursor].text.trimStart();
        if (candidate.startsWith(marker)) {
          closed = true;
          break;
        }
        body.push(lines[cursor].text);
      }
      blocks.push({ kind: "code", offset: line.offset, lang, text: body.join("\n"), closed });
      index = closed ? cursor + 1 : cursor;
      continue;
    }

    const heading = HEADING.exec(trimmed);
    if (heading !== null) {
      const level = Math.min(heading[1].length, 4) as 1 | 2 | 3 | 4;
      blocks.push({
        kind: "heading",
        offset: line.offset,
        level,
        inlines: parseInline(heading[2].trim()),
      });
      index += 1;
      continue;
    }

    if (RULE.test(trimmed)) {
      blocks.push({ kind: "hr", offset: line.offset });
      index += 1;
      continue;
    }

    if (trimmed.startsWith(">")) {
      const quoted: string[] = [];
      let cursor = index;
      for (; cursor < lines.length; cursor += 1) {
        const candidate = lines[cursor].text.trimStart();
        if (!candidate.startsWith(">")) break;
        quoted.push(candidate.replace(/^>\s?/, ""));
      }
      blocks.push({
        kind: "quote",
        offset: line.offset,
        blocks: parseBlocks(splitLines(quoted.join("\n"), line.offset)),
      });
      index = cursor;
      continue;
    }

    if (isTableStart(line, lines[index + 1])) {
      const head = splitRow(line.text).map(parseInline);
      const rows: Inline[][][] = [];
      let cursor = index + 2;
      for (; cursor < lines.length; cursor += 1) {
        const candidate = lines[cursor];
        if (candidate.text.trim() === "" || !candidate.text.includes("|")) break;
        rows.push(splitRow(candidate.text).map(parseInline));
      }
      blocks.push({ kind: "table", offset: line.offset, head, rows });
      index = cursor;
      continue;
    }

    const listItem = LIST_ITEM.exec(line.text);
    if (listItem !== null) {
      const ordered = /\d/.test(listItem[2]);
      const items: Inline[][] = [];
      let current: string[] = [];
      let cursor = index;
      for (; cursor < lines.length; cursor += 1) {
        const candidate = lines[cursor];
        if (candidate.text.trim() === "") break;
        const marker = LIST_ITEM.exec(candidate.text);
        if (marker !== null && marker[1].length < 2) {
          if (current.length > 0) items.push(parseInline(current.join(" ")));
          current = [marker[3]];
          continue;
        }
        if (marker !== null) {
          current.push(marker[3]);
          continue;
        }
        if (candidate.text.startsWith("  ")) {
          current.push(candidate.text.trim());
          continue;
        }
        break;
      }
      if (current.length > 0) items.push(parseInline(current.join(" ")));
      blocks.push({ kind: "list", offset: line.offset, ordered, items });
      index = cursor;
      continue;
    }

    // 段落：吃到空行或下一个块起始行。
    const paragraphLines: SourceLine[] = [];
    let cursor = index;
    for (; cursor < lines.length; cursor += 1) {
      const candidate = lines[cursor];
      if (candidate.text.trim() === "") break;
      if (cursor > index && isBlockStart(candidate, lines[cursor + 1])) break;
      paragraphLines.push(candidate);
    }
    blocks.push({
      kind: "paragraph",
      offset: line.offset,
      inlines: joinParagraph(paragraphLines),
    });
    index = cursor;
  }
  return blocks;
}

function splitRow(text: string): string[] {
  let value = text.trim();
  if (value.startsWith("|")) value = value.slice(1);
  if (value.endsWith("|")) value = value.slice(0, -1);
  return value.split("|").map((cell) => cell.trim());
}

function joinParagraph(lines: SourceLine[]): Inline[] {
  const inlines: Inline[] = [];
  lines.forEach((line, position) => {
    const hard = /(?: {2,}|\\)$/.test(line.text);
    const content = hard ? line.text.replace(/(?: {2,}|\\)$/, "") : line.text.replace(/\s+$/, "");
    inlines.push(...parseInline(content));
    if (position < lines.length - 1) inlines.push(hard ? { kind: "br" } : { kind: "text", text: " " });
  });
  return mergeText(inlines);
}

function mergeText(inlines: Inline[]): Inline[] {
  const merged: Inline[] = [];
  for (const inline of inlines) {
    const last = merged[merged.length - 1];
    if (inline.kind === "text") {
      if (last !== undefined && last.kind === "text") {
        merged[merged.length - 1] = { kind: "text", text: last.text + inline.text };
        continue;
      }
      if (inline.text === "") continue;
    }
    merged.push(inline);
  }
  return merged;
}

function findClosing(text: string, needle: string, from: number): number {
  return text.indexOf(needle, from);
}

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  const pushText = (value: string) => {
    if (value === "") return;
    const last = out[out.length - 1];
    if (last !== undefined && last.kind === "text") {
      out[out.length - 1] = { kind: "text", text: last.text + value };
      return;
    }
    out.push({ kind: "text", text: value });
  };
  let index = 0;
  while (index < text.length) {
    const char = text[index];

    if (char === "`") {
      let run = 0;
      while (text[index + run] === "`") run += 1;
      const marker = "`".repeat(run);
      const end = findClosing(text, marker, index + run);
      if (end === -1) {
        pushText(marker);
        index += run;
        continue;
      }
      out.push({ kind: "code", text: text.slice(index + run, end) });
      index = end + run;
      continue;
    }

    if (char === "[" ) {
      const match = LINK.exec(text.slice(index));
      if (match !== null) {
        const target = classifyTarget(match[2]);
        if (target.kind === "blocked") pushText(match[0]);
        else out.push({ kind: "link", label: match[1], target, raw: match[0] });
        index += match[0].length;
        continue;
      }
      pushText(char);
      index += 1;
      continue;
    }

    if (char === "*" || char === "_") {
      const double = text.startsWith(char + char, index);
      const marker = double ? char + char : char;
      const end = findClosing(text, marker, index + marker.length);
      if (end > index + marker.length) {
        const children = parseInline(text.slice(index + marker.length, end));
        out.push(double ? { kind: "strong", children } : { kind: "em", children });
        index = end + marker.length;
        continue;
      }
      pushText(marker);
      index += marker.length;
      continue;
    }

    if (char === "~" && text.startsWith("~~", index)) {
      const end = findClosing(text, "~~", index + 2);
      if (end > index + 2) {
        out.push({ kind: "del", children: parseInline(text.slice(index + 2, end)) });
        index = end + 2;
        continue;
      }
      pushText("~~");
      index += 2;
      continue;
    }

    pushText(char);
    index += 1;
  }
  return out;
}
