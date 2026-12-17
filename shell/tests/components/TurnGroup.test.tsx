// @vitest-environment jsdom
import { useState, type ReactNode } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ToolRow from "../../src/components/ToolRow";
import TurnGroup from "../../src/components/TurnGroup";
import type { TurnGroupRow } from "../../src/core/groups";
import type { PhaseView } from "../../src/core/phases";
import type { ToolCard } from "../../src/core/tools";

function group(overrides: Partial<TurnGroupRow> = {}): TurnGroupRow {
  return {
    kind: "turn-group",
    turn: 2,
    seq: 10,
    running: true,
    startedAt: "2026-12-10T00:00:00Z",
    endedAt: null,
    steps: 1,
    toolCalls: 1,
    counts: {},
    stats: { editedPaths: [], readFiles: 0, commands: 0 },
    liveCategory: null,
    stopReason: null,
    ...overrides,
  };
}

function phase(text: string, overrides: Partial<PhaseView> = {}): PhaseView {
  return { phase: "thinking", text, detail: null, seq: 5, ...overrides };
}

function card(overrides: Partial<ToolCard> = {}): ToolCard {
  return {
    callId: "c1",
    name: "bash",
    intent: "terminal",
    status: "running",
    summary: "命令已执行",
    detail: "ls",
    stat: null,
    args: { command: "ls" },
    resultText: null,
    outcome: null,
    approval: null,
    cancelled: false,
    stepId: "s1",
    callSeq: 1,
    resultSeq: null,
    ...overrides,
  };
}

interface HarnessProps {
  view: TurnGroupRow;
  phase: PhaseView | null;
  nowMs: number;
  children?: ReactNode;
}

function Harness({ view, phase: current, nowMs, children }: HarnessProps) {
  const [open, setOpen] = useState(false);
  return (
    <TurnGroup
      view={view}
      open={open}
      phase={current}
      nowMs={nowMs}
      onToggle={() => setOpen((value) => !value)}
    >
      {children}
    </TurnGroup>
  );
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("TurnGroup 折叠", () => {
  it("运行中也有唯一 disclosure，默认收起", () => {
    render(<Harness view={group()} phase={phase("正在思考")} nowMs={0} />);

    const turnGroup = screen.getByTestId("turn-group");
    expect(turnGroup).toHaveAttribute("data-turn", "2");
    expect(turnGroup).toHaveAttribute("data-running", "true");
    expect(turnGroup).toHaveAttribute("data-open", "false");
    expect(screen.getAllByRole("button", { expanded: false })).toHaveLength(1);
    expect(screen.queryByRole("region")).toBeNull();
    const chevron = turnGroup.querySelector('svg[viewBox="0 0 16 16"]');
    expect(chevron).not.toBeNull();
    expect(chevron?.getAttribute("class")).not.toContain("rotate-90");
  });

  it("点开后子行容器出现在标题行之后，子行自身仍收起", () => {
    render(
      <Harness view={group()} phase={phase("正在运行命令")} nowMs={0}>
        <ToolRow card={card()} />
      </Harness>,
    );

    fireEvent.click(screen.getByRole("button", { expanded: false }));

    const turnGroup = screen.getByTestId("turn-group");
    expect(turnGroup).toHaveAttribute("data-open", "true");
    const region = screen.getByRole("region");
    const button = screen.getByRole("button", { expanded: true });
    expect(region.id).toBe(button.getAttribute("aria-controls"));
    expect(
      screen.getByTestId("turn-group").querySelector('svg[viewBox="0 0 16 16"]')?.getAttribute("class"),
    ).toContain("rotate-90");

    const block = screen.getByTestId("turn-block");
    expect(block.firstElementChild).toBe(turnGroup);
    expect(block.lastElementChild).toBe(region);

    const tool = screen.getByTestId("tool-row");
    expect(tool).toHaveAttribute("data-expanded", "false");
    expect(tool.querySelector('[role="region"]')).toBeNull();
  });

  it("嵌套子行展开时 Esc 只收子行、回焦子行按钮，父轮保持展开", () => {
    render(
      <Harness view={group()} phase={phase("正在运行命令")} nowMs={0}>
        <ToolRow card={card()} />
      </Harness>,
    );
    fireEvent.click(screen.getByRole("button", { name: "展开本轮过程" }));
    const toolRow = screen.getByTestId("tool-row");
    const toolButton = toolRow.querySelector<HTMLButtonElement>("button[aria-expanded]");
    expect(toolButton).not.toBeNull();
    fireEvent.click(toolButton!);
    expect(toolRow).toHaveAttribute("data-expanded", "true");

    fireEvent.keyDown(toolButton!, { key: "Escape" });
    expect(toolRow).toHaveAttribute("data-expanded", "false");
    expect(screen.getByTestId("turn-group")).toHaveAttribute("data-open", "true");
    expect(document.activeElement).toBe(toolButton);
  });

  it("Esc 收起并回焦到父行按钮", () => {
    render(<Harness view={group()} phase={phase("正在思考")} nowMs={0} />);
    fireEvent.click(screen.getByRole("button", { expanded: false }));

    const button = screen.getByRole("button", { expanded: true });
    fireEvent.keyDown(screen.getByTestId("turn-block"), { key: "Escape" });

    expect(screen.getByTestId("turn-group")).toHaveAttribute("data-open", "false");
    expect(document.activeElement).toBe(button);
  });
});

describe("TurnGroup 标题与元信息", () => {
  it.each(["正在等待模型响应", "正在思考", "正在运行命令", "正在重试（第 2 次）"])(
    "运行中标题只写相位「执行中」，具体动作留给动作行：%s",
    (text) => {
      const { rerender } = render(
        <Harness view={group()} phase={phase("正在思考")} nowMs={0} />,
      );
      rerender(<Harness view={group()} phase={phase(text)} nowMs={0} />);
      expect(screen.getByTestId("turn-group-title").textContent).toBe("执行中");
    },
  );

  it.each([
    ["approval", "等待你的审批"],
    ["question", "等待你的回答"],
  ] as const)("运行中等待类相位写进标题：%s", (kind, label) => {
    render(
      <Harness view={group()} phase={phase("等待", { phase: kind })} nowMs={0} />,
    );
    expect(screen.getByTestId("turn-group-title").textContent).toBe(label);
  });

  it("结束后用聚合标题，忽略相位词", () => {
    const view = group({
      running: false,
      endedAt: "2026-12-10T00:00:07Z",
      counts: { commands: 1 },
    });
    render(<Harness view={view} phase={phase("正在思考")} nowMs={0} />);
    expect(screen.getByTestId("turn-group-title").textContent).toBe("已执行命令");
    expect(screen.getByTestId("turn-group-title").className).not.toContain("status-shimmer");
    expect(screen.getByTestId("turn-phase").textContent).toBe("已完成");
  });

  it("空闲（无相位词）显示聚合标题", () => {
    render(<Harness view={group({ running: false, endedAt: "2026-12-10T00:00:01Z" })} phase={null} nowMs={0} />);
    expect(screen.getByTestId("turn-group-title").textContent).toBe("已完成分析");
  });

  it("运行中标题不扫光，元信息与省略号不可朗读", () => {
    const { rerender } = render(
      <Harness view={group({ running: true })} phase={phase("正在思考")} nowMs={1_000} />,
    );
    const title = screen.getByTestId("turn-group-title");
    expect(title).toHaveAttribute("aria-live", "polite");
    expect(title.className).not.toContain("status-shimmer");
    // 运行中相位只写在标题里，右侧不再重复一条「执行中」。
    expect(screen.queryByTestId("turn-phase")).toBeNull();

    const meta = screen.getByTestId("turn-group-meta");
    expect(meta).toHaveAttribute("aria-hidden", "true");
    expect(meta.textContent).toMatch(/· \d+s···$/);
    expect(meta.className).toContain("tabular-nums");
    expect(document.querySelectorAll("[aria-live]")).toHaveLength(1);

    rerender(<Harness view={group()} phase={phase("正在思考")} nowMs={9_000} />);
    expect(screen.getByTestId("turn-group-title").textContent).toBe("执行中");
  });

  it("运行中时长用客户端锚点，不读日志 ts", () => {
    vi.spyOn(Date, "now").mockReturnValue(1_000);
    const startedAt = "2026-12-10T00:00:00Z";
    const { rerender } = render(
      <Harness view={group({ startedAt })} phase={phase("正在思考")} nowMs={1_000} />,
    );
    expect(screen.getByTestId("turn-group-meta").textContent).toBe("· 1s···");

    rerender(<Harness view={group({ startedAt })} phase={phase("正在思考")} nowMs={7_000} />);
    expect(screen.getByTestId("turn-group-meta").textContent).toBe("· 6s···");
  });

  it("结束元信息是固定串（用时 · 步数 · 工具调用）", () => {
    const view = group({
      running: false,
      startedAt: "2026-12-10T00:00:00Z",
      endedAt: "2026-12-10T00:00:07Z",
      steps: 3,
      toolCalls: 4,
    });
    render(<Harness view={view} phase={null} nowMs={0} />);
    const meta = screen.getByTestId("turn-group-meta");
    expect(meta.textContent).toMatch(/用时 7s · 3 步 · 4 次工具调用/);
    expect(meta.className).toContain("tabular-nums");
  });

  it("awaiting 超 10s 的等待提示用中性色", () => {
    vi.spyOn(Date, "now").mockReturnValue(1_000);
    const { rerender } = render(
      <Harness
        view={group()}
        phase={phase("正在等待模型响应", { phase: "awaiting", seq: 5 })}
        nowMs={1_000}
      />,
    );
    expect(screen.queryByTestId("status-hint")).toBeNull();

    rerender(
      <Harness
        view={group()}
        phase={phase("正在等待模型响应", { phase: "awaiting", seq: 5 })}
        nowMs={12_000}
      />,
    );
    const hint = screen.getByTestId("status-hint");
    expect(hint.className).toContain("text-fg-muted");
    expect(hint.className).not.toContain("text-amber");
  });

  it("活跃轮根容器挂 sweep-host，结束轮不挂；展开体无引导线", () => {
    const { rerender } = render(
      <Harness view={group({ running: true })} phase={phase("正在思考")} nowMs={1_000} />,
    );
    expect(screen.getByTestId("turn-block").className).toContain("sweep-host");
    const surface = screen.getByTestId("turn-group");
    expect(surface.className).toContain("min-h-6");
    expect(surface.className).not.toContain("rounded-md");
    expect(surface.className).not.toContain("hover:bg-surface-hover");
    fireEvent.click(screen.getByRole("button", { name: "展开本轮过程" }));
    const region = screen.getByRole("region");
    expect(region.className).toContain("pl-1");
    expect(region.className).toContain("space-y-0.5");
    expect(region.className).not.toContain("border-l");

    rerender(
      <Harness view={group({ running: false, endedAt: "2026-12-10T00:00:07Z" })} phase={null} nowMs={0} />,
    );
    expect(screen.getByTestId("turn-block").className).not.toContain("sweep-host");
  });
});
