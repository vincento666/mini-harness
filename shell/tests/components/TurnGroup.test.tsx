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
    counts: {},
    files: [],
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
  rate?: number | null;
  children?: ReactNode;
}

function Harness({ view, phase: current, nowMs, rate, children }: HarnessProps) {
  const [open, setOpen] = useState(false);
  return (
    <TurnGroup
      view={view}
      open={open}
      phase={current}
      nowMs={nowMs}
      rate={rate}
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

describe("TurnGroup 标题行", () => {
  it("标题行只有文字可点，箭头与标题同在左侧，行尾没有状态词或统计", () => {
    const view = group({ running: false, endedAt: "2026-12-10T00:00:07Z", counts: { commands: 1 } });
    render(<Harness view={view} phase={null} nowMs={0} />);

    const head = screen.getByTestId("turn-group");
    // 行容器本身不再可点：唯一可点区域是包着标题文字的那个按钮。
    expect(head.tagName).toBe("DIV");
    expect(head.querySelectorAll("button")).toHaveLength(1);
    const toggle = screen.getByTestId("turn-title-button");
    expect(toggle.tagName).toBe("BUTTON");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    // 行尾不再挂时长、token/s、次数或「已完成」。
    expect(head.textContent).toBe("已执行命令");
    expect(screen.queryByTestId("turn-phase")).toBeNull();
    expect(screen.queryByTestId("turn-elapsed")).toBeNull();
    expect(screen.queryByTestId("turn-group-meta")).toBeNull();
    const chev = head.querySelector(".turn-chev");
    expect(chev).not.toBeNull();
    // 箭头属于标题按钮：紧跟标题，不挂在行尾。
    expect(toggle.lastElementChild).toBe(chev);
  });

  it("点图标或行尾空白不切换；箭头与标题同属一个按钮，点箭头也切换", () => {
    const view = group({ running: false, endedAt: "2026-12-10T00:00:07Z", counts: { commands: 1 } });
    render(<Harness view={view} phase={null} nowMs={0} />);
    const head = screen.getByTestId("turn-group");
    const toggle = screen.getByTestId("turn-title-button");

    fireEvent.click(screen.getByTestId("turn-group-icon"));
    // 容器自己（行尾空白）也不响应。
    fireEvent.click(head);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByTestId("turn-stats")).toBeNull();

    fireEvent.click(head.querySelector(".turn-chev") as HTMLElement);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
  });

  it("展开后才露本轮统计与回合速率，收起态仍只有标题且没有速率", () => {
    const view = group({
      running: false,
      endedAt: "2026-12-10T00:00:07Z",
      steps: 3,
      counts: { commands: 2, read: 1 },
      files: ["notes.md"],
    });
    render(<Harness view={view} phase={null} nowMs={0} rate={24} />);

    const head = screen.getByTestId("turn-group");
    // 收起态：行尾没有任何速率文字，也没有「轮」这类常量统计。
    expect(head).not.toHaveTextContent("token/s");
    expect(head).not.toHaveTextContent("轮");
    expect(screen.queryByTestId("turn-rate")).toBeNull();
    expect(screen.queryByTestId("turn-stats")).toBeNull();
    fireEvent.click(screen.getByTestId("turn-title-button"));
    const stats = screen.getByTestId("turn-stats");
    // 「1 轮」是常量：不再占一席。
    expect(stats).not.toHaveTextContent("轮");
    expect(stats).toHaveTextContent("3 步");
    expect(stats).toHaveTextContent("3 次工具调用");
    expect(stats).toHaveTextContent("1 个文件");
    expect(screen.getByTestId("turn-rate")).toHaveTextContent("回合均值 24 token/s");
  });

  it("没有工具语义的收尾轮不画折叠行，正文直接留在画布上", () => {
    render(<Harness view={group({ running: false, endedAt: "2026-12-10T00:00:01Z" })} phase={null} nowMs={0} />);
    expect(screen.queryByTestId("turn-block")).toBeNull();
    expect(screen.queryByTestId("turn-group")).toBeNull();
  });

  it("运行中标题写事件语义，等待类相位写等待，行尾不重复", () => {
    const { rerender } = render(
      <Harness view={group({ liveCategory: "commands", counts: { commands: 1 } })} phase={phase("正在运行命令")} nowMs={1_000} />,
    );
    expect(screen.getByTestId("turn-group-title").textContent).toBe("正在运行命令");

    rerender(
      <Harness
        view={group()}
        phase={phase("等待审批", { phase: "approval" })}
        nowMs={1_000}
      />,
    );
    expect(screen.getByTestId("turn-group-title").textContent).toBe("等待你的审批");

    rerender(
      <Harness
        view={group()}
        phase={phase("等待回答", { phase: "question" })}
        nowMs={1_000}
      />,
    );
    expect(screen.getByTestId("turn-group-title").textContent).toBe("等待你的回答");
  });

  it("图标只取事件语义：读文件给 file，没有工具语义时不画图标", () => {
    const { rerender } = render(
      <Harness
        view={group({ running: false, endedAt: "2026-12-10T00:00:07Z", counts: { read: 1 } })}
        phase={null}
        nowMs={0}
      />,
    );
    expect(screen.getByTestId("turn-group-icon")).toHaveAttribute("data-icon", "file");

    rerender(
      <Harness
        view={group({ running: true, counts: {}, liveCategory: null })}
        phase={phase("正在分析请求")}
        nowMs={0}
      />,
    );
    // 没有工具语义：不拿系统主题图标占位。
    expect(screen.queryByTestId("turn-group-icon")).toBeNull();
    expect(screen.queryByTestId("kapok-icon")).toBeNull();
  });

  it("Esc 收起并回焦到标题按钮", () => {
    const view = group({ running: false, endedAt: "2026-12-10T00:00:07Z", counts: { commands: 1 } });
    render(<Harness view={view} phase={null} nowMs={0} />);
    const toggle = screen.getByTestId("turn-title-button");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");

    fireEvent.keyDown(screen.getByTestId("turn-block"), { key: "Escape" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(document.activeElement).toBe(toggle);
  });

  it("展开后过程行进入 region，收起后离开 DOM；子行自身折叠独立", () => {
    const view = group({ running: false, endedAt: "2026-12-10T00:00:07Z", counts: { commands: 1 } });
    render(
      <Harness view={view} phase={null} nowMs={0}>
        <ToolRow card={card()} />
      </Harness>,
    );

    expect(screen.queryByTestId("tool-row")).toBeNull();
    fireEvent.click(screen.getByTestId("turn-title-button"));
    const region = screen.getByRole("region");
    expect(region.id).toBe(screen.getByTestId("turn-title-button").getAttribute("aria-controls"));
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-expanded", "false");

    fireEvent.click(screen.getByTestId("tool-row").querySelector("button[aria-expanded]") as HTMLButtonElement);
    expect(screen.getByTestId("tool-row")).toHaveAttribute("data-expanded", "true");
    fireEvent.keyDown(screen.getByTestId("tool-row").querySelector("button[aria-expanded]") as HTMLButtonElement, {
      key: "Escape",
    });
    expect(screen.getByTestId("turn-title-button")).toHaveAttribute("aria-expanded", "true");
  });
});
