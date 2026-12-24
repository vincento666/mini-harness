import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import { initialProjection, reduce } from "../../src/core/reduce";
import { transcript } from "../../src/core/transcript";

const SHELL_ROOT = process.cwd();
const FIXTURE = "tests/fixtures/mock-turn.jsonl";

interface DisplayMessage {
  role: string;
  content: string;
}

/** 与内核 `fold` 同口径：只留画布里的 user/assistant 文本。 */
function shellProjection(): DisplayMessage[] {
  const records = readFileSync(path.join(SHELL_ROOT, FIXTURE), "utf8")
    .split("\n")
    .filter((line) => line !== "")
    .map((line) => JSON.parse(line) as EventRecord);
  let state = initialProjection;
  for (const record of records) {
    state = reduce(state, { kind: "durable", type: record.type, seq: record.seq, record });
  }
  return transcript(state.records).flatMap((row) =>
    row.kind === "message" ? [{ role: row.role, content: row.text }] : [],
  );
}

describe("内核 fold ↔ 壳 reducer 差分", () => {
  it("同一段捕获帧的消息序列逐条相等", () => {
    const output = execFileSync(
      "uv",
      // 必须 frozen：裸 `uv run` 会重新解析依赖，`aiohttp>=3.14.5` 在 Python 3.13 上无解。
      ["run", "--frozen", "--project", "..", "python", "tests/kernel_projection.py", FIXTURE],
      { cwd: SHELL_ROOT, encoding: "utf8", timeout: 120_000 },
    );
    const kernel = JSON.parse(output) as DisplayMessage[];
    const shell = shellProjection();

    expect(shell.length).toBeGreaterThan(1);
    expect(shell).toEqual(kernel);
  });
});
