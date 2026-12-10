// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import type { EventRecord } from "../../src/core/events";
import MemoryBadge from "../../src/components/MemoryBadge";

let seq = 0;
function record(payload: Record<string, unknown>): EventRecord {
  return { schema_version: 2, type: "memory/loaded", session_id: "s", seq: seq++, ts: "2026-12-10T00:00:00Z", payload };
}

describe("MemoryBadge", () => {
  afterEach(cleanup);

  it("零注入时徽标不占 DOM", () => {
    render(<MemoryBadge records={[]} />);
    expect(screen.queryByTestId("memory-badge")).toBeNull();
  });

  it("多 scope 支持展开，索引模式列出 topic 并按最新记录计数", async () => {
    seq = 0;
    render(
      <MemoryBadge
        records={[
          record({ scope: "project", kind: "index", path: "/w/MEMORY.md", content: "(topics/a.md) (topics/b.md)" }),
          record({ scope: "project", kind: "index", path: "/w/MEMORY.md", content: "(topics/c.md)" }),
          record({ scope: "user", kind: "index", path: "/w/USER.md", content: "(topics/u.md)" }),
        ]}
      />,
    );
    expect(screen.getByTestId("memory-scopes")).toHaveTextContent("project · user");
    await userEvent.click(screen.getByTestId("memory-toggle"));
    expect(screen.getAllByTestId("memory-scope")).toHaveLength(2);
    const topics = screen.getAllByTestId("memory-topic").map((item) => item.textContent);
    expect(topics).toEqual(["topics/c.md", "topics/u.md"]);
  });

  it("非索引模式只显示文件名；truncated 标注已截断", async () => {
    seq = 0;
    render(
      <MemoryBadge
        records={[record({ scope: "project", kind: "file", path: "/w/MEMORY.md", content: "(topics/a.md)", truncated: true })]}
      />,
    );
    await userEvent.click(screen.getByTestId("memory-toggle"));
    expect(screen.getByTestId("memory-scope")).toHaveTextContent("MEMORY.md");
    expect(screen.getByTestId("memory-scope")).not.toHaveTextContent("topic");
    expect(screen.getByTestId("memory-truncated")).toHaveTextContent("已截断");
  });
});
