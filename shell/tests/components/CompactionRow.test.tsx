// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import CompactionRow from "../../src/components/CompactionRow";
import ContextBanner from "../../src/components/ContextBanner";

const ROW = {
  kind: "compaction" as const,
  seq: 20,
  start: 10,
  end: 19,
  count: 10,
  tokensBefore: 1000,
  tokensAfter: 220,
  summary: "摘要正文",
  expandable: true,
};

describe("CompactionRow", () => {
  afterEach(cleanup);

  it("折叠态只有「已压缩」，展开后才给条数、token 与摘要", async () => {
    render(<CompactionRow row={ROW} />);
    const header = screen.getByTestId("compaction-header");
    expect(header).toHaveTextContent("已压缩");
    expect(header).not.toHaveTextContent("10 条");
    expect(header).not.toHaveTextContent("1000 → 220 token");
    expect(screen.queryByTestId("compaction-summary")).toBeNull();
    expect(screen.getByTestId("compaction-chevron").getAttribute("class")).not.toContain("is-open");

    await userEvent.click(header);
    expect(header).toHaveTextContent("10 条");
    expect(header).toHaveTextContent("1000 → 220 token");
    expect(screen.getByTestId("compaction-summary")).toHaveTextContent("摘要正文");
    expect(screen.getByTestId("compaction-chevron").getAttribute("class")).toContain("is-open");
  });

  it("非法区间只显示「已压缩」且禁止展开", async () => {
    render(
      <CompactionRow
        row={{ ...ROW, start: null, end: null, count: null, tokensBefore: null, tokensAfter: null, expandable: false }}
      />,
    );
    expect(screen.getByTestId("compaction-row")).toHaveAttribute("data-expandable", "false");
    expect(screen.getByTestId("compaction-header")).toHaveTextContent("已压缩");
    expect(screen.getByTestId("compaction-header")).not.toHaveTextContent("条");
    await userEvent.click(screen.getByTestId("compaction-header"));
    expect(screen.queryByTestId("compaction-summary")).toBeNull();
  });
});

describe("ContextBanner", () => {
  afterEach(cleanup);

  it("逐字显示超窗文案与 code/detail", () => {
    render(<ContextBanner code="CONTEXT_WINDOW_EXCEEDED" detail="超出 128000" />);
    const banner = screen.getByTestId("context-banner");
    expect(banner).toHaveTextContent("上下文超出窗口预算");
    expect(banner).toHaveTextContent("CONTEXT_WINDOW_EXCEEDED");
    expect(banner).toHaveTextContent("超出 128000");
  });
});
