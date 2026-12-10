import type { EventRecord } from "./events";

/** 乐观气泡：发送成功后先显示，durable `user/message` 到达即收口。 */
export interface PendingMessage {
  id: number;
  content: string;
  queued: boolean;
  baselineSeq: number;
}

function contentOf(record: EventRecord): string {
  const content = record.payload.content;
  return typeof content === "string" ? content : "";
}

/** 同内容且 seq 在发送基线之后的 durable `user/message` 视为这条乐观消息的落盘版本。 */
export function reconcilePending(
  pending: readonly PendingMessage[],
  records: readonly EventRecord[],
): PendingMessage[] {
  return pending.filter(
    (message) =>
      !records.some(
        (record) =>
          record.seq > message.baselineSeq &&
          record.type === "user/message" &&
          contentOf(record) === message.content,
      ),
  );
}
