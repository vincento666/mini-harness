// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import KapokIcon from "../../src/components/KapokIcon";

const reference = readFileSync(
  join(process.cwd(), "..", "docs", "kapok-dot-icon.svg"),
  "utf8",
);
const referenceSegments = [...reference.matchAll(/<path d="([^"]+)"/g)].map((match) => match[1]);

afterEach(cleanup);

describe("KapokIcon", () => {
  it("六段点阵 d 与基准 SVG 逐字一致", () => {
    expect(referenceSegments).toHaveLength(6);
    const { container } = render(<KapokIcon running={false} />);
    const segments = [...container.querySelectorAll("clipPath > path")].map((path) =>
      path.getAttribute("d"),
    );
    expect(segments).toEqual(referenceSegments);
  });

  it("模式逐字取自基准：5×5、点半径 2.1", () => {
    const { container } = render(<KapokIcon running={false} />);
    const pattern = container.querySelector("pattern");
    expect(pattern).toHaveAttribute("width", "5");
    expect(pattern).toHaveAttribute("height", "5");
    expect(container.querySelector("pattern > circle")).toHaveAttribute("r", "2.1");
  });

  it("静态层 35%，不跑时不渲染扫光层", () => {
    const { container } = render(<KapokIcon running={false} />);
    expect(container.querySelector('g[opacity="0.35"]')).not.toBeNull();
    expect(container.querySelector('[data-testid="kapok-sweep"]')).toBeNull();
  });

  it("运行中另加 85% 高亮层，挂 kapok-sweep 遮罩", () => {
    const { container } = render(<KapokIcon running />);
    const sweep = container.querySelector('[data-testid="kapok-sweep"]');
    expect(sweep).not.toBeNull();
    expect(sweep?.tagName.toLowerCase()).toBe("g");
    expect(sweep).toHaveAttribute("opacity", "0.85");
    expect(sweep?.getAttribute("class")).toContain("kapok-sweep");
  });

  it("根节点带 testid、data-running、整层 aria-hidden、16px", () => {
    const { container } = render(<KapokIcon running />);
    const root = container.querySelector('[data-testid="kapok-icon"]');
    expect(root).not.toBeNull();
    expect(root).toHaveAttribute("data-running", "true");
    expect(root).toHaveAttribute("aria-hidden", "true");
    expect(root?.getAttribute("class")).toContain("size-4");
    const svg = root?.querySelector("svg");
    expect(svg).toHaveAttribute("viewBox", "0 0 106 102");
    expect(svg).toHaveAttribute("width", "16");
    expect(svg).toHaveAttribute("height", "16");
  });

  it("两个实例的 pattern 与 clipPath id 不同", () => {
    const { container } = render(
      <div>
        <KapokIcon running={false} />
        <KapokIcon running={false} />
      </div>,
    );
    const patternIds = [...container.querySelectorAll("pattern")].map((node) => node.id);
    const clipIds = [...container.querySelectorAll("clipPath")].map((node) => node.id);
    expect(patternIds).toHaveLength(2);
    expect(new Set(patternIds).size).toBe(2);
    expect(new Set(clipIds).size).toBe(2);
  });
});
