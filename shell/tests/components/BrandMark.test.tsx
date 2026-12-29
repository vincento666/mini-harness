// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import BrandMark from "../../src/components/BrandMark";

afterEach(cleanup);

const GRID = [-12, -6, 0, 6, 12];

describe("BrandMark", () => {
  it("渲染 25 个 r=2.05 的圆点，坐标覆盖 5×5 点阵", () => {
    const { container } = render(<BrandMark />);
    const dots = [...container.querySelectorAll("g > circle")];
    expect(dots).toHaveLength(25);
    expect(dots.every((dot) => dot.getAttribute("r") === "2.05")).toBe(true);
    const positions = dots.map((dot) => [
      Number(dot.getAttribute("cx")),
      Number(dot.getAttribute("cy")),
    ]);
    const expected = GRID.flatMap((y) => GRID.map((x) => [x, y]));
    expect(positions).toEqual(expect.arrayContaining(expected));
    expect(new Set(positions.map(([x, y]) => `${x},${y}`)).size).toBe(25);
  });

  it("viewBox 与裁切圆符合原型", () => {
    const { container } = render(<BrandMark />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("viewBox", "-13.5 -13.5 27 27");
    const clip = container.querySelector("clipPath > circle");
    expect(clip).toHaveAttribute("cx", "0");
    expect(clip).toHaveAttribute("cy", "0");
    expect(clip).toHaveAttribute("r", "13.6");
    const clipId = container.querySelector("clipPath")?.id;
    expect(container.querySelector("g")?.getAttribute("clip-path")).toBe(`url(#${clipId})`);
  });

  it("两个实例的 clipPath id 不同且各自引用自己的 id", () => {
    const { container } = render(
      <div>
        <BrandMark />
        <BrandMark />
      </div>,
    );
    const ids = [...container.querySelectorAll("clipPath")].map((node) => node.id);
    expect(ids).toHaveLength(2);
    expect(new Set(ids).size).toBe(2);
    const clips = [...container.querySelectorAll("g")].map((node) =>
      node.getAttribute("clip-path"),
    );
    expect(clips).toEqual([`url(#${ids[0]})`, `url(#${ids[1]})`]);
  });

  it("颜色为 #c87762", () => {
    const { container } = render(<BrandMark />);
    expect(container.querySelector("g")?.getAttribute("fill")).toBe("#c87762");
  });

  it("默认尺寸 16.5px，可覆盖 size 与 className", () => {
    const { container, rerender } = render(<BrandMark />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("width", "16.5");
    expect(svg).toHaveAttribute("height", "16.5");
    const root = container.querySelector(".brand-mark") as HTMLElement;
    expect(root.style.getPropertyValue("--brand-mark-size")).toBe("16.5px");

    rerender(<BrandMark size={24} className="custom-mark" />);
    expect(container.querySelector("svg")).toHaveAttribute("width", "24");
    expect(container.querySelector("svg")).toHaveAttribute("height", "24");
    expect(container.querySelector(".brand-mark.custom-mark")).not.toBeNull();
    expect(
      (container.querySelector(".brand-mark") as HTMLElement).style.getPropertyValue(
        "--brand-mark-size",
      ),
    ).toBe("24px");
  });

  it("可选 title 渲染为可访问名称，缺省整层 aria-hidden", () => {
    const { container, rerender } = render(<BrandMark />);
    expect(container.querySelector(".brand-mark")).toHaveAttribute("aria-hidden", "true");

    rerender(<BrandMark title="mini-harness" />);
    const root = container.querySelector(".brand-mark");
    expect(root).toHaveAttribute("role", "img");
    expect(root).toHaveAttribute("aria-label", "mini-harness");
    expect(root).not.toHaveAttribute("aria-hidden");
    expect(container.querySelector("svg title")?.textContent).toBe("mini-harness");
  });
});
