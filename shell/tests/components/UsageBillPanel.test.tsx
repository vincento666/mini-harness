// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EventRecord } from "../../src/core/events";
import UsageBillPanel from "../../src/components/UsageBillPanel";

const exportEventLog = vi.fn<(sessionId: string) => Promise<readonly EventRecord[]>>();

function record(
  type: string,
  seq: number,
  payload: Record<string, unknown>,
  ts = "2026-12-10T00:00:00Z",
): EventRecord {
  return { schema_version: 2, type, session_id: "s", seq, ts, payload };
}

const RECORDS: EventRecord[] = [
  record("turn/start", 0, { turn_id: "t1" }),
  record("step/start", 1, { step_id: "s1" }),
  record("model/response", 2, {
    step_id: "s1",
    usage: { input_tokens: 10, output_tokens: 3 },
  }),
  record("step/start", 3, { step_id: "s2" }),
  record("model/response", 4, {
    step_id: "s2",
    usage: { input_tokens: 20, output_tokens: 4 },
  }),
  record("turn/end", 5, { stop_reason: "model_stop" }),
  record("turn/start", 6, { turn_id: "t2" }),
  record("step/start", 7, { step_id: "s3" }),
  record("turn/end", 8, { stop_reason: "model_stop" }),
];

function renderPanel(foldedTurns = 0) {
  return render(
    <UsageBillPanel
      records={RECORDS}
      sessionId="session-abcdef"
      foldedTurns={foldedTurns}
      exportEventLog={exportEventLog}
      onClose={() => undefined}
    />,
  );
}

function readBlobBytes(blob: Blob): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(new Uint8Array(reader.result as ArrayBuffer));
    reader.onerror = () => reject(reader.error);
    reader.readAsArrayBuffer(blob);
  });
}

describe("UsageBillPanel", () => {
  const createObjectURL = vi.fn((_blob: Blob): string => "blob:usage");
  const revokeObjectURL = vi.fn();
  let blobs: Blob[];

  beforeEach(() => {
    blobs = [];
    createObjectURL.mockReset();
    createObjectURL.mockImplementation((blob: Blob) => {
      blobs.push(blob);
      return "blob:usage";
    });
    revokeObjectURL.mockReset();
    exportEventLog.mockReset();
    class FakeUrl extends URL {
      static createObjectURL = createObjectURL;
      static revokeObjectURL = revokeObjectURL;
    }
    vi.stubGlobal("URL", FakeUrl);
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("显示总量、按轮、按步与不完整标记", () => {
    renderPanel();
    expect(screen.getByTestId("usage-bill-total")).toHaveTextContent("输入 30");
    const turns = screen.getAllByTestId("usage-bill-turn");
    expect(turns).toHaveLength(2);
    expect(turns[0]).toHaveTextContent("30 / 0 / 0 / 7");
    expect(turns[1]).toHaveAttribute("data-complete", "false");
    expect(screen.getByTestId("usage-bill-incomplete")).toHaveTextContent("不完整");
    expect(screen.getAllByTestId("usage-bill-step")).toHaveLength(2);
  });

  it("分页时显示已折叠注记", () => {
    renderPanel(2);
    expect(screen.getByTestId("usage-bill-folded-note")).toHaveTextContent("已折叠 2 轮");
  });

  it("导出 CSV：BOM、固定列、步→轮→总计，且不发网络请求", async () => {
    renderPanel();
    await userEvent.click(screen.getByTestId("usage-bill-csv"));
    expect(createObjectURL).toHaveBeenCalledTimes(1);
    const bytes = await readBlobBytes(blobs[0]);
    expect(Array.from(bytes.slice(0, 3))).toEqual([0xef, 0xbb, 0xbf]);
    const text = new TextDecoder().decode(bytes.slice(3));
    expect(text.startsWith("scope,id,index")).toBe(true);
    const lines = text.split("\n");
    expect(lines).toHaveLength(1 + 2 + 2 + 1);
    expect(lines[1]).toBe("step,s1,1,10,0,0,3,0");
    expect(lines[lines.length - 1]).toBe("total,session-abcdef,,30,0,0,7,0");
    expect(exportEventLog).not.toHaveBeenCalled();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:usage");
  });

  it("导出事件日志：按 seq 逐行 JSONL，走 history 取数", async () => {
    exportEventLog.mockResolvedValueOnce(RECORDS);
    renderPanel();
    await userEvent.click(screen.getByTestId("usage-bill-log"));
    await waitFor(() => expect(createObjectURL).toHaveBeenCalledTimes(1));
    const text = new TextDecoder().decode(await readBlobBytes(blobs[0]));
    const lines = text.trimEnd().split("\n");
    expect(lines).toHaveLength(RECORDS.length);
    expect(JSON.parse(lines[0])).toMatchObject({ seq: 0, type: "turn/start" });
    expect(JSON.parse(lines[1])).toMatchObject({ seq: 1, type: "step/start" });
    expect(exportEventLog).toHaveBeenCalledWith("session-abcdef");
  });

  it("导出失败时不下载文件并显示重试文案", async () => {
    exportEventLog.mockRejectedValueOnce(new Error("boom"));
    renderPanel();
    await userEvent.click(screen.getByTestId("usage-bill-log"));
    expect(await screen.findByTestId("usage-log-error")).toHaveTextContent("失败");
    expect(createObjectURL).not.toHaveBeenCalled();
  });

  it("Esc 关闭面板", async () => {
    const onClose = vi.fn();
    render(
      <UsageBillPanel
        records={RECORDS}
        sessionId="s"
        foldedTurns={0}
        exportEventLog={exportEventLog}
        onClose={onClose}
      />,
    );
    await userEvent.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
