#!/usr/bin/env node
/**
 * 把一份真实会话 JSONL 压成可入库的 durable 帧 fixture。
 *
 * 只保留壳投影需要的 durable 事件（带 id/seq），丢弃 ephemeral 帧与流式 chunk；
 * 长文本按上限截断，避免 fixture 膨胀。用法：
 *
 *   node shell/scripts/capture-fixture.mjs /path/to/session.jsonl shell/tests/fixtures/<name>.jsonl
 */
import { readFileSync, writeFileSync } from "node:fs";

const KEEP = new Set([
  "session/start",
  "session/end",
  "turn/start",
  "turn/end",
  "user/message",
  "assistant/message",
  "goal/updated",
  "todo/updated",
  "tool/call",
  "tool/result",
  "present/artifact",
  "error/fence",
]);

const MAX_TEXT = 2000;

function truncate(value, depth = 0) {
  if (typeof value === "string") return value.length > MAX_TEXT ? `${value.slice(0, MAX_TEXT)}…` : value;
  if (Array.isArray(value)) return value.map((item) => truncate(item, depth + 1));
  if (value && typeof value === "object") {
    const out = {};
    for (const [key, inner] of Object.entries(value)) out[key] = truncate(inner, depth + 1);
    return out;
  }
  return value;
}

const [, , source, target] = process.argv;
if (!source || !target) {
  console.error("usage: node shell/scripts/capture-fixture.mjs <session.jsonl> <fixture.jsonl>");
  process.exit(2);
}

const lines = readFileSync(source, "utf8")
  .split("\n")
  .filter((line) => line.trim() !== "")
  .map((line) => JSON.parse(line));

const durable = lines.filter(
  (record) => KEEP.has(record.type) && Number.isInteger(record.seq),
);

// 重新编号，保证 fixture 自身 seq 连续，同时保留事件顺序。
const fixture = durable.map((record, index) => ({
  schema_version: record.schema_version,
  type: record.type,
  session_id: "fixture",
  seq: index,
  ts: record.ts,
  payload: truncate(record.payload ?? {}),
}));

writeFileSync(target, fixture.map((record) => JSON.stringify(record)).join("\n") + "\n");
console.error(`wrote ${fixture.length} durable events -> ${target}`);
