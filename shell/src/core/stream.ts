import type { EventRecord } from "./events";

export type StreamBlockKind = "text" | "reasoning" | "tool-call";

export interface StreamBlock {
  kind: StreamBlockKind;
  text: string;
}

export interface StepStream {
  blocks: Map<number, StreamBlock>;
  finalized: boolean;
}

export type StreamTable = Map<string, StepStream>;

function textValue(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function indexValue(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value : null;
}

function kindValue(value: unknown): StreamBlockKind | null {
  return value === "text" || value === "reasoning" || value === "tool-call" ? value : null;
}

/**
 * 把一个 durable `assistant/chunk` 累进流式表。只认 chunk 的 `type` / `block_index`，
 * 不读 ephemeral delta；同一 `step_id` 定稿后不再接受任何 chunk。
 */
export function applyChunk(table: StreamTable, record: EventRecord): void {
  if (record.type !== "assistant/chunk") return;
  const stepId = record.payload.step_id;
  if (typeof stepId !== "string") return;
  const blockIndex = indexValue(record.payload.block_index);
  if (blockIndex === null) return;

  let stream = table.get(stepId);
  if (stream === undefined) {
    stream = { blocks: new Map(), finalized: false };
    table.set(stepId, stream);
  }
  if (stream.finalized) return;

  const chunkType = record.payload.type;
  if (chunkType === "block-start") {
    const kind = kindValue(record.payload.kind);
    if (kind === null) return;
    stream.blocks.set(blockIndex, { kind, text: "" });
    return;
  }

  if (chunkType === "text-delta" || chunkType === "reasoning-delta") {
    const kind: StreamBlockKind = chunkType === "text-delta" ? "text" : "reasoning";
    const block = stream.blocks.get(blockIndex) ?? { kind, text: "" };
    block.kind = kind;
    block.text += textValue(record.payload.text);
    stream.blocks.set(blockIndex, block);
    return;
  }

  if (chunkType === "tool-call-delta") {
    const block = stream.blocks.get(blockIndex) ?? { kind: "tool-call", text: "" };
    block.kind = "tool-call";
    block.text += textValue(record.payload.fragment);
    stream.blocks.set(blockIndex, block);
  }
}

/** 某一步当前累积的正文/思考文本；没有流式态时返回空串。 */
export function streamText(
  table: StreamTable,
  stepId: string,
): { text: string; reasoning: string; planning: boolean } {
  const stream = table.get(stepId);
  if (stream === undefined) return { text: "", reasoning: "", planning: false };
  let text = "";
  let reasoning = "";
  let planning = false;
  for (const block of stream.blocks.values()) {
    if (block.kind === "text") text += block.text;
    else if (block.kind === "reasoning") reasoning += block.text;
    else if (block.kind === "tool-call") planning = true;
  }
  return { text, reasoning, planning };
}

/** 定稿后 `step_id` 不再接受迟到 chunk；重放时同样生效。 */
export function finalizeStep(table: StreamTable, stepId: string): void {
  const stream = table.get(stepId);
  if (stream !== undefined) stream.finalized = true;
}

export function isStepFinalized(table: StreamTable, stepId: string): boolean {
  return table.get(stepId)?.finalized ?? false;
}

export function reasoningOfBlocks(blocks: readonly unknown[]): string {
  return blocks
    .filter(
      (block): block is { type: "reasoning"; text: string } =>
        typeof block === "object" &&
        block !== null &&
        (block as Record<string, unknown>).type === "reasoning" &&
        typeof (block as Record<string, unknown>).text === "string" &&
        ((block as Record<string, unknown>).text as string) !== "",
    )
    .map((block) => block.text)
    .join("\n");
}

export function textOfBlocks(blocks: readonly unknown[]): string {
  return blocks
    .filter(
      (block): block is { type: "text"; text: string } =>
        typeof block === "object" &&
        block !== null &&
        (block as Record<string, unknown>).type === "text" &&
        typeof (block as Record<string, unknown>).text === "string" &&
        ((block as Record<string, unknown>).text as string) !== "",
    )
    .map((block) => block.text)
    .join("\n");
}
