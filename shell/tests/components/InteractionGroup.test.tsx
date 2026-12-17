// @vitest-environment jsdom
import { useState } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import InteractionGroup from "../../src/components/InteractionGroup";
import type { InteractionView } from "../../src/core/interactions";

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
}

function Harness({ item, nowMs = 0, defaultOpen = false }: HarnessProps) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <InteractionGroup view={item} open={open} nowMs={nowMs} onToggle={() => setOpen((value) => !value)}>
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
  it("总标题带轮/步/工具/文件/读写命令五项指标，用时在标题文案里", () => {
    render(<Harness item={view()} />);

    expect(screen.getByTestId("interaction-metric-turns")).toHaveTextContent("2 轮");
    expect(screen.getByTestId("interaction-metric-steps")).toHaveTextContent("5 步");
    expect(screen.getByTestId("interaction-metric-toolCalls")).toHaveTextContent("4 次工具调用");
    expect(screen.getByTestId("interaction-metric-files")).toHaveTextContent("1 个文件");
    expect(screen.getByTestId("interaction-metric-io")).toHaveTextContent("读 2 · 写 1 · 命令 1");
    expect(screen.queryByTestId("interaction-metric-elapsed")).toBeNull();
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("已完成，用时 9 秒");
  });

  it("进行中挂共享扫光时钟，结束后不挂（UAT-B3）", () => {
    const { rerender } = render(<Harness item={view({ running: true, stopReason: null })} />);
    expect(screen.getByTestId("interaction-group").className).toContain("sweep-host");

    rerender(<Harness item={view()} />);
    expect(screen.getByTestId("interaction-group").className).not.toContain("sweep-host");
  });

  it("进行中与中断各自有自己的状态字", () => {
    const { rerender } = render(<Harness item={view({ running: true, stopReason: null })} />);
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("交互进行中");
    expect(screen.getByTestId("interaction-group")).toHaveAttribute("data-state", "running");

    rerender(<Harness item={view({ interrupted: true })} />);
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("交互已中断");
    expect(screen.getByTestId("interaction-group")).toHaveAttribute("data-state", "interrupted");

    rerender(<Harness item={view()} />);
    expect(screen.getByTestId("interaction-title")).toHaveTextContent("已完成，用时 9 秒");
  });
});
