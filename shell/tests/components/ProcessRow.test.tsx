// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ProcessRow from "../../src/components/ProcessRow";

describe("ProcessRow", () => {
  afterEach(cleanup);

  it("收起时只渲染摘要行，aria-expanded 为 false", () => {
    render(
      <ProcessRow
        testId="demo"
        summary="命令已执行"
        toggleLabel="展开命令详情"
        data={{ status: "ok", count: 2 }}
      >
        <p>结果正文</p>
      </ProcessRow>,
    );

    const row = screen.getByTestId("demo");
    expect(row).toHaveAttribute("data-status", "ok");
    expect(row).toHaveAttribute("data-count", "2");
    expect(screen.getByTestId("demo-summary")).toHaveTextContent("命令已执行");
    expect(screen.getByRole("button", { name: "展开命令详情" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(screen.queryByRole("region")).toBeNull();
    expect(row).not.toHaveTextContent("结果正文");
  });

  it("点摘要行展开，展开体与按钮通过 aria-controls 配对", () => {
    render(
      <ProcessRow testId="demo" summary="命令已执行" toggleLabel="展开命令详情">
        <p>结果正文</p>
      </ProcessRow>,
    );

    const button = screen.getByRole("button", { name: "展开命令详情" });
    fireEvent.click(button);

    expect(button).toHaveAttribute("aria-expanded", "true");
    const region = screen.getByRole("region");
    expect(region).toHaveTextContent("结果正文");
    expect(region).toHaveAttribute("id", button.getAttribute("aria-controls"));
  });

  it("动作按钮不改变展开态", () => {
    const onAction = vi.fn();
    render(
      <ProcessRow
        testId="demo"
        summary="命令已执行"
        toggleLabel="展开命令详情"
        actions={
          <button type="button" data-testid="demo-action" onClick={onAction}>
            详情
          </button>
        }
      >
        <p>结果正文</p>
      </ProcessRow>,
    );

    fireEvent.click(screen.getByTestId("demo-action"));

    expect(onAction).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "展开命令详情" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("展开态下按 Esc 收起并把焦点还给摘要按钮", () => {
    render(
      <ProcessRow testId="demo" summary="命令已执行" toggleLabel="展开命令详情">
        <p>结果正文</p>
      </ProcessRow>,
    );

    const button = screen.getByRole("button", { name: "展开命令详情" });
    fireEvent.click(button);
    button.focus();
    fireEvent.keyDown(button, { key: "Escape" });

    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("region")).toBeNull();
    expect(document.activeElement).toBe(button);
  });

  it("collapsible=false 时没有 disclosure、chevron 与展开体", () => {
    render(
      <ProcessRow
        testId="demo"
        summary="已完成 · 2 步"
        collapsible={false}
        expanded
      >
        <p>结果正文</p>
      </ProcessRow>,
    );

    const row = screen.getByTestId("demo");
    expect(row.querySelector("button[aria-expanded]")).toBeNull();
    expect(row.querySelector("svg")).toBeNull();
    expect(screen.queryByRole("region")).toBeNull();
    expect(screen.getByTestId("demo-summary")).toHaveTextContent("已完成 · 2 步");
  });
});
