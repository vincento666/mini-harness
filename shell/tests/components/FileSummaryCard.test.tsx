// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import FileSummaryCard from "../../src/components/FileSummaryCard";

afterEach(cleanup);

const FILES = [
  { path: "loop/CURRENT.md", added: 2, removed: 2 },
  { path: "loop/VERIFIERS.md", added: 1, removed: 1 },
  { path: "specs/013-board-view/archive/0132-pass-ledger.md", added: 30, removed: 0 },
  { path: "specs/013-board-view/report.md", added: 81, removed: 0 },
  { path: "specs/013-board-view/tasks.md", added: 5, removed: 14 },
];

describe("FileSummaryCard", () => {
  it("标题给总文件数，副行给总增删；收起只列前四个", () => {
    render(<FileSummaryCard files={FILES} onOpen={vi.fn()} />);

    expect(screen.getByTestId("file-summary-card")).toHaveTextContent("已编辑 5 个文件");
    expect(screen.getByTestId("file-summary-total")).toHaveTextContent("+119");
    expect(screen.getByTestId("file-summary-total")).toHaveTextContent("-17");
    expect(screen.getAllByTestId("file-summary-row")).toHaveLength(4);
    expect(screen.getByTestId("file-summary-toggle")).toHaveTextContent("全部 5 个文件");
  });

  it("展开后列出全部文件，再点收起", () => {
    render(<FileSummaryCard files={FILES} onOpen={vi.fn()} />);

    fireEvent.click(screen.getByTestId("file-summary-toggle"));
    expect(screen.getAllByTestId("file-summary-row")).toHaveLength(5);
    expect(screen.getByTestId("file-summary-toggle")).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(screen.getByTestId("file-summary-toggle"));
    expect(screen.getAllByTestId("file-summary-row")).toHaveLength(4);
  });

  it("点一行把该文件交给右栏 diff", () => {
    const onOpen = vi.fn();
    render(<FileSummaryCard files={FILES} onOpen={onOpen} />);

    fireEvent.click(screen.getAllByTestId("file-summary-row")[1]!);
    expect(onOpen).toHaveBeenCalledWith("loop/VERIFIERS.md");
  });

  it("没有改动文件时不渲染卡片", () => {
    const { container } = render(<FileSummaryCard files={[]} onOpen={vi.fn()} />);
    expect(container.querySelector('[data-testid="file-summary-card"]')).toBeNull();
  });
});
