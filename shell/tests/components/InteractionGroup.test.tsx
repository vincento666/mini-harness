// @vitest-environment jsdom
import { useState } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import InteractionGroup from "../../src/components/InteractionGroup";
import type { InteractionView } from "../../src/core/interactions";
import type { RateSummary } from "../../src/core/metering";
import type { PhaseView } from "../../src/core/phases";

function view(overrides: Partial<InteractionView> = {}): InteractionView {
  return {
    index: 1,
    startSeq: 0,
    endSeq: 9,
    running: false,
    interrupted: false,
    stopReason: "MODEL_COMPLETED",
    metrics: {
      turns: 2,
      steps: 5,
      toolCalls: 4,
      editedFiles: 1,
      reads: 2,
      writes: 1,
      commands: 1,
      startedAt: "2026-12-17T00:00:00Z",
      endedAt: "2026-12-17T00:00:09Z",
    },
    ...overrides,
  };
}

interface HarnessProps {
  item: InteractionView;
  nowMs?: number;
  defaultOpen?: boolean;
  rate?: RateSummary | null;
  phase?: PhaseView | null;
}

function Harness({
  item,
  nowMs = 0,
  defaultOpen = false,
  rate = null,
  phase = null,
}: HarnessProps) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <InteractionGroup
      view={item}
      open={open}
      nowMs={nowMs}
      rate={rate}
      phase={phase}
      onToggle={() => setOpen((value) => !value)}
    >
      <div data-testid="interaction-child">过程内容</div>
    </InteractionGroup>
  );
}

afterEach(() => {
  cleanup();
});

describe("InteractionGroup 折叠与可达性", () => {
  it("默认收起：只有标题行，过程内容不在 DOM", () => {
    render(<Harness item={view()} />);

    const group = screen.getByTestId("interaction-group");
    expect(group).toHaveAttribute("data-state", "done");
    expect(screen.getByTestId("interaction-title")).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("region")).toBeNull();
    expect(screen.queryByTestId("interaction-child")).toBeNull();
  });

  it("点开后在标题行之后出现过程区，再点收起", async () => {
    const user = userEvent.setup();
    render(<Harness item={view()} />);

    const title = screen.getByTestId("interaction-title");
    await user.click(title);

    const group = screen.getByTestId("interaction-group");
    expect(group).toHaveClass("is-open");
    expect(title).toHaveAttribute("aria-expanded", "true");
    const region = screen.getByRole("region");
    expect(region.id).toBe(title.getAttribute("aria-controls"));
    expect(screen.getByTestId("interaction-child")).toBeVisible();
    expect(group.lastElementChild).toBe(region);

    await user.click(title);
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("键盘 Enter 展开、Space 收起", async () => {
    const user = userEvent.setup();
    render(<Harness item={view()} />);

    const title = screen.getByTestId("interaction-title");
    title.focus();
    await user.keyboard("{Enter}");
    expect(title).toHaveAttribute("aria-expanded", "true");

    await user.keyboard(" ");
    expect(title).toHaveAttribute("aria-expanded", "false");
  });

  it("Esc 收起并回焦到标题按钮", async () => {
    render(<Harness item={view()} defaultOpen />);

    const title = screen.getByTestId("interaction-title");
    expect(title).toHaveAttribute("aria-expanded", "true");
    fireEvent.keyDown(screen.getByTestId("interaction-group"), { key: "Escape" });

    expect(title).toHaveAttribute("aria-expanded", "false");
    expect(document.activeElement).toBe(title);
  });
});

describe("InteractionGroup 指标与状态", () => {
  it("收起态只留标题、折叠箭头与回合平均速率，操作统计不露出", () => {
    render(
      <Harness
        item={view()}
        rate={{ tokensPerSecond: 123, tokens: 120, seconds: 10, steps: 3, running: false }}
      />,
    );

    expect(screen.getByTestId("interaction-title")).toHaveTextContent("已完成，用时 9 秒");
    expect(screen.queryByTestId("interaction-metrics")).toBeNull();
    expect(screen.queryByTestId("interaction-sep")).toBeNull();
    expect(screen.queryByTestId("interaction-metric-toolCalls")).toBeNull();
    expect(screen.queryByTestId("interaction-metric-files")).toBeNull();
    expect(screen.getByTestId("interaction-rate")).toHaveTextContent("123 token/s");
  });

  it("展开后才给操作统计：标题 → 竖线 → 统计 → 箭头，行尾仍留速率", () => {
    render(
      <Harness
        item={view()}
        defaultOpen
        rate={{ tokensPerSecond: 123, tokens: 120, seconds: 10, steps: 3, running: false }}
      />,
    );

    const head = screen.getByTestId("interaction-group").firstElementChild as HTMLElement;
    const order = Array.from(head.children).map((node) => node.getAttribute("data-testid"));
    const sepAt = order.indexOf("interaction-sep");
    expect(sepAt).toBeGreaterThan(order.indexOf("interaction-title"));
    expect(order[sepAt + 1]).toBe("interaction-metrics");
    expect(order).toContain("interaction-rate");
    expect(screen.getByTestId("interaction-sep")).toHaveTextContent("|");
    expect(screen.getByTestId("interaction-metric-toolCalls")).toHaveTextContent("4 次工具调用");
    expect(screen.getByTestId("interaction-rate")).toHaveTextContent("123 token/s");
  });

  it("展开态给全五项指标，收起态不重复出现 elapsed 指标", () => {
    render(<Harness item={view()} defaultOpen />);

    expect(screen.getByTestId("interaction-metric-turns")).toHaveTextContent("2 轮");
    expect(screen.getByTestId("interaction-metric-steps")).toHaveTextContent("5 步");
    expect(screen.getByTestId("interaction-metric-toolCalls")).toHaveTextContent("4 次工具调用");
    expect(screen.getByTestId("interaction-metric-files")).toHaveTextContent("1 个文件");
    expect(screen.getByTestId("interaction-metric-io")).toHaveTextContent("读 2 · 写 1 · 命令 1");
    expect(screen.queryByTestId("interaction-metric-elapsed")).toBeNull();
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("已完成，用时 9 秒");
  });

  it("回合平均速率贴在最右；收起态标题后面只有箭头", () => {
    render(
      <Harness
        item={view()}
        rate={{ tokensPerSecond: 123, tokens: 120, seconds: 10, steps: 3, running: false }}
      />,
    );

    const rate = screen.getByTestId("interaction-rate");
    expect(rate).toHaveTextContent("123 token/s");
    expect(rate).toHaveAttribute("data-state", "settled");
    const head = screen.getByTestId("interaction-group").firstElementChild as HTMLElement;
    // 标题 → 箭头 → 回合速率（最右）；统计块不占位。
    const order = Array.from(head.children).map((node) => node.getAttribute("data-testid"));
    expect(order.slice(1)).toEqual(["interaction-title", null, "interaction-rate"]);
    expect(head.lastElementChild).toBe(rate);
  });

  it("速率算不出时流式给省略号、结束后不占位", () => {
    const { rerender } = render(
      <Harness
        item={view({ running: true, stopReason: null })}
        rate={{ tokensPerSecond: null, tokens: 0, seconds: 0, steps: 0, running: true }}
      />,
    );
    expect(screen.getByTestId("interaction-rate")).toHaveTextContent("…");
    expect(screen.getByTestId("interaction-rate")).toHaveAttribute("data-state", "running");

    rerender(<Harness item={view()} rate={null} />);
    expect(screen.queryByTestId("interaction-rate")).toBeNull();
  });

  it("进行中挂共享扫光时钟，结束后不挂（UAT-B3）", () => {
    const { rerender } = render(<Harness item={view({ running: true, stopReason: null })} />);
    expect(screen.getByTestId("interaction-group").className).toContain("sweep-host");

    rerender(<Harness item={view()} />);
    expect(screen.getByTestId("interaction-group").className).not.toContain("sweep-host");
  });

  it("进行中与中断各自有自己的状态字", () => {
    const { rerender } = render(<Harness item={view({ running: true, stopReason: null })} />);
    // 没有相位事件时回落到「交互进行中」（有相位就写实际动作，见下一条）。
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("交互进行中");
    expect(screen.getByTestId("interaction-group")).toHaveAttribute("data-state", "running");

    rerender(<Harness item={view({ interrupted: true })} />);
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("交互已中断");
    expect(screen.getByTestId("interaction-group")).toHaveAttribute("data-state", "interrupted");

    rerender(<Harness item={view()} />);
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("已完成，用时 9 秒");
  });

  it("运行中标题写当前动作，秒数在同一行右侧；结束态不再有秒数", () => {
    const item = view({ running: true, stopReason: null });
    item.metrics.startedAt = "2026-12-17T00:00:00Z";
    item.metrics.endedAt = null;
    const { rerender } = render(
      <Harness
        item={item}
        nowMs={Date.parse("2026-12-17T00:00:07Z")}
        phase={{ phase: "tool", text: "正在运行命令", detail: "sleep 6", seq: 3 }}
      />,
    );

    // 「执行中」那一行已经并进来：标题就是动作，秒数在同一行右侧。
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("正在运行命令");
    expect(screen.queryByText("执行中")).toBeNull();
    expect(screen.getByTestId("interaction-elapsed")).toHaveTextContent("7s");

    rerender(<Harness item={view()} nowMs={0} />);
    expect(screen.queryByTestId("interaction-elapsed")).toBeNull();
  });
});
