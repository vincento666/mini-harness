// @vitest-environment jsdom
import { useState } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import StepGroup from "../../src/components/StepGroup";
import type { StepGroupRow } from "../../src/core/groups";

function view(overrides: Partial<StepGroupRow> = {}): StepGroupRow {
  return {
    kind: "step-group",
    step: 2,
    turn: 1,
    seq: 5,
    running: false,
    toolCalls: 2,
    hasText: true,
    ...overrides,
  };
}

function Harness({ item, defaultOpen = false }: { item: StepGroupRow; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <StepGroup view={item} open={open} onToggle={() => setOpen((value) => !value)}>
      <div data-testid="step-child">动作行</div>
    </StepGroup>
  );
}

afterEach(() => {
  cleanup();
});

describe("StepGroup 折叠与标题", () => {
  it("默认收起：只有标题与元信息，动作行不在 DOM", () => {
    render(<Harness item={view()} />);

    const block = screen.getByTestId("step-block");
    expect(block).toHaveAttribute("data-state", "done");
    expect(screen.getByTestId("step-group")).toHaveAttribute("data-open", "false");
    expect(screen.getByTestId("step-title")).toHaveTextContent("步骤 2");
    expect(screen.getByTestId("step-title")).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("step-meta")).toHaveTextContent("2 个工具 · 有正文");
    expect(screen.queryByRole("region")).toBeNull();
    expect(screen.queryByTestId("step-child")).toBeNull();
  });

  it("点开后动作行出现在标题行之后，再点收起", async () => {
    const user = userEvent.setup();
    render(<Harness item={view()} />);

    const title = screen.getByTestId("step-title");
    await user.click(title);

    expect(screen.getByTestId("step-block")).toHaveClass("is-open");
    expect(title).toHaveAttribute("aria-expanded", "true");
    const region = screen.getByRole("region");
    expect(region.id).toBe(title.getAttribute("aria-controls"));
    expect(screen.getByTestId("step-child")).toBeVisible();
    expect(screen.getByTestId("step-block").lastElementChild).toBe(region);

    await user.click(title);
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("键盘 Enter 展开、Space 收起，Esc 收起并回焦", async () => {
    const user = userEvent.setup();
    render(<Harness item={view({ running: true })} />);

    const title = screen.getByTestId("step-title");
    title.focus();
    await user.keyboard("{Enter}");
    expect(title).toHaveAttribute("aria-expanded", "true");

    await user.keyboard(" ");
    expect(title).toHaveAttribute("aria-expanded", "false");

    await user.keyboard("{Enter}");
    fireEvent.keyDown(screen.getByTestId("step-group"), { key: "Escape" });
    expect(title).toHaveAttribute("aria-expanded", "false");
    expect(document.activeElement).toBe(title);
  });

  it("正在执行的那一步改用运行态，元信息零项时说「无输出」", () => {
    render(<Harness item={view({ running: true, toolCalls: 0, hasText: false })} defaultOpen />);

    expect(screen.getByTestId("step-block")).toHaveAttribute("data-state", "running");
    expect(screen.getByTestId("step-meta")).toHaveTextContent("无输出");
    expect(screen.getByTestId("step-child")).toBeVisible();
  });
});
