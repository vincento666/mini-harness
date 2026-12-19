// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, describe, expect, it } from "vitest";
import ProviderIcon from "../../src/components/ProviderIcon";

afterEach(cleanup);

function mark(ui: ReactElement): HTMLElement {
  render(ui);
  return screen.getByTestId("provider-icon");
}

describe("ProviderIcon", () => {
  it("四家预设用内联品牌 mark，尺寸默认 16px", () => {
    for (const [preset, brand] of [
      ["deepseek", "deepseek"],
      ["openai", "openai"],
      ["anthropic", "anthropic"],
      ["openrouter", "openrouter"],
    ] as const) {
      cleanup();
      const node = mark(<ProviderIcon name={preset} preset={preset} />);
      expect(node.tagName.toLowerCase()).toBe("svg");
      expect(node).toHaveAttribute("data-kind", "brand");
      expect(node).toHaveAttribute("data-brand", brand);
      expect(node).toHaveAttribute("width", "16");
      expect(node).toHaveAttribute("height", "16");
      expect(node.getAttribute("aria-hidden")).toBe("true");
    }
  });

  it("按名字也能认品牌（含 claude / gpt 别名）", () => {
    cleanup();
    expect(mark(<ProviderIcon name="Claude" />)).toHaveAttribute("data-brand", "anthropic");
    cleanup();
    expect(mark(<ProviderIcon name="gpt-4.1" />)).toHaveAttribute("data-brand", "openai");
  });

  it("自定义 provider 用按名字哈希配色的首字母 monogram", () => {
    cleanup();
    const first = mark(<ProviderIcon name="my-lab" />);
    expect(first.tagName.toLowerCase()).toBe("span");
    expect(first).toHaveAttribute("data-kind", "monogram");
    expect(first).toHaveTextContent("M");
    expect(first).toHaveStyle({ width: "16px", height: "16px" });
    const background = first.style.backgroundColor;

    cleanup();
    const again = mark(<ProviderIcon name="my-lab" />);
    expect(again.style.backgroundColor).toBe(background);
    cleanup();
    const other = mark(<ProviderIcon name="other-lab" />);
    expect(other.style.backgroundColor).not.toBe(background);
  });

  it("只给得出端点时 monogram 取主机名首字母，不同端点不同色", () => {
    cleanup();
    const lab = mark(<ProviderIcon name="https://lab.example.com/v1" />);
    expect(lab).toHaveTextContent("L");
    const labBackground = lab.style.backgroundColor;

    cleanup();
    const other = mark(<ProviderIcon name="https://gateway.internal:8080/v1" />);
    expect(other).toHaveTextContent("G");
    expect(other.style.backgroundColor).not.toBe(labBackground);
  });

  it("名字左侧 8px 由调用方的 gap-2 提供，图标本身不自带外边距", () => {
    const node = mark(<ProviderIcon name="deepseek" preset="deepseek" />);
    expect(node.getAttribute("class")).toContain("provider-brand");
    expect(node.style.marginRight).toBe("");
  });
});
