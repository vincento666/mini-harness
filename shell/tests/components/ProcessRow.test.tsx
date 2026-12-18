// @vitest-environment jsdom
import { useState, type ComponentProps } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ProcessRow from "../../src/components/ProcessRow";

type HarnessProps = Omit<ComponentProps<typeof ProcessRow>, "expanded" | "onToggle">;

/** 消费者一律受控：这里只替身父组件保管 expanded。 */
function Harness(props: HarnessProps) {
  const [expanded, setExpanded] = useState(false);
  return <ProcessRow {...props} expanded={expanded} onToggle={() => setExpanded((v) => !v)} />;
}

describe("ProcessRow", () => {
  afterEach(cleanup);

  it("折叠态只留标题与箭头，计数 meta 展开后才进同一行", () => {
    render(
      <Harness
        testId="demo"
        summary="命令已执行"
        toggleLabel="展开命令详情"
        meta={<span data-testid="demo-meta">+2 −1</span>}
      >
        <p>结果正文</p>
      </Harness>,
    );

    expect(screen.queryByTestId("demo-meta")).toBeNull();
    expect(screen.getByTestId("demo-summary").className).toContain("items-center");
    expect(screen.getByTestId("demo-summary").className).not.toContain("flex-wrap");
    expect(screen.getByTestId("demo-chevron")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "展开命令详情" }));
    expect(screen.getByTestId("demo-meta")).toHaveTextContent("+2 −1");
    // 箭头仍是标题簇的一员，计数排在它后面，同一行不换行。
    const summary = screen.getByTestId("demo-summary");
    expect(summary.firstElementChild?.querySelector('[data-testid="demo-chevron"]')).not.toBeNull();
    expect(summary.className).not.toContain("flex-wrap");
  });

  it("收起时只渲染摘要行，aria-expanded 与 data-expanded 为 false", () => {
    render(
      <Harness
        testId="demo"
        summary="命令已执行"
        toggleLabel="展开命令详情"
        data={{ status: "ok", count: 2 }}
      >
        <p>结果正文</p>
      </Harness>,
    );

    const row = screen.getByTestId("demo");
    expect(row).toHaveAttribute("data-status", "ok");
    expect(row).toHaveAttribute("data-count", "2");
    expect(row).toHaveAttribute("data-expanded", "false");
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
      <Harness testId="demo" summary="命令已执行" toggleLabel="展开命令详情">
        <p>结果正文</p>
      </Harness>,
    );

    const button = screen.getByRole("button", { name: "展开命令详情" });
    fireEvent.click(button);

    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByTestId("demo")).toHaveAttribute("data-expanded", "true");
    const region = screen.getByRole("region");
    expect(region).toHaveTextContent("结果正文");
    expect(region).toHaveAttribute("id", button.getAttribute("aria-controls"));
  });

  it("动作按钮不改变展开态", () => {
    const onAction = vi.fn();
    render(
      <Harness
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
      </Harness>,
    );

    fireEvent.click(screen.getByTestId("demo-action"));

    expect(onAction).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "展开命令详情" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("展开态下在行内任意焦点处按 Esc 都收起并回焦摘要按钮", () => {
    render(
      <Harness testId="demo" summary="命令已执行" toggleLabel="展开命令详情">
        <button type="button" data-testid="demo-inner">
          行内控件
        </button>
      </Harness>,
    );

    const button = screen.getByRole("button", { name: "展开命令详情" });
    fireEvent.click(button);
    const inner = screen.getByTestId("demo-inner");
    inner.focus();
    fireEvent.keyDown(inner, { key: "Escape" });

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
        onToggle={() => undefined}
      >
        <p>结果正文</p>
      </ProcessRow>,
    );

    const row = screen.getByTestId("demo");
    expect(row.querySelector("button[aria-expanded]")).toBeNull();
    expect(row.querySelector("svg")).toBeNull();
    expect(row).not.toHaveAttribute("data-expanded");
    expect(screen.queryByRole("region")).toBeNull();
    expect(screen.getByTestId("demo-summary")).toHaveTextContent("已完成 · 2 步");
  });

  it("摘要行 24px 无圆角无 hover 底色，展开体纯缩进无引导线", () => {
    render(
      <Harness testId="demo" summary="命令已执行" toggleLabel="展开命令详情">
        <p>结果正文</p>
      </Harness>,
    );
    const surface = screen.getByTestId("demo-surface");
    expect(surface.className).toContain("min-h-5");
    expect(surface.className).not.toContain("rounded-md");
    expect(surface.className).not.toContain("hover:bg-surface-hover");
    expect(screen.getByTestId("demo").className).toContain("step");
    expect(screen.getByTestId("demo-summary").className).toContain("flex");
    fireEvent.click(screen.getByRole("button", { name: "展开命令详情" }));
    const region = screen.getByRole("region");
    // 只有末端行展开后的内容缩进；行标题本身与非末端层级对齐。
    expect(region.className).toContain("pl-3");
    expect(region.className).not.toContain("ml-6");
    expect(region.className).toContain("space-y-0.5");
    expect(region.className).not.toContain("border-l");
  });
});
