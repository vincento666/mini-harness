// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ArtifactCard from "../../src/components/ArtifactCard";
import MessageText from "../../src/components/MessageText";
import { initialProjection } from "../../src/core/reduce";
import { useAppStore } from "../../src/stores/app";

describe("MessageText", () => {
  afterEach(cleanup);

  it("相对路径内链点击打开文件", () => {
    const onOpenFile = vi.fn();
    render(<MessageText text="看[这里](docs/a.md#L10)" onOpenFile={onOpenFile} />);
    fireEvent.click(screen.getByTestId("internal-link"));
    expect(onOpenFile).toHaveBeenCalledWith("docs/a.md", 10);
  });

  it("外链新标签并带 noopener noreferrer", () => {
    render(<MessageText text="[官网](https://example.com)" onOpenFile={vi.fn()} />);
    const link = screen.getByRole("link");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
    expect(link.getAttribute("rel")).toContain("noreferrer");
  });

  it("危险协议与裸路径不渲染链接", () => {
    render(<MessageText text="[x](javascript:alert(1)) docs/a.md" onOpenFile={vi.fn()} />);
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.queryByTestId("internal-link")).not.toBeInTheDocument();
  });
});

describe("ArtifactCard", () => {
  afterEach(() => {
    cleanup();
    useAppStore.setState({
      rightRailOpen: false,
      rightRailTab: "file",
      activeArtifact: null,
      projection: initialProjection,
    });
  });

  it("点击设置工件选中态并展开右栏工件页", () => {
    render(<ArtifactCard path="out/report.md" title="报告" />);
    expect(screen.getByTestId("artifact-card")).toHaveTextContent("报告");
    expect(screen.getByTestId("artifact-card")).toHaveTextContent("out/report.md");
    fireEvent.click(screen.getByTestId("artifact-card"));
    expect(useAppStore.getState().activeArtifact).toEqual({ path: "out/report.md", title: "报告" });
    expect(useAppStore.getState().rightRailOpen).toBe(true);
    expect(useAppStore.getState().rightRailTab).toBe("artifact");
  });
});
