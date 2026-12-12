// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../../src/core/markdown", () => ({
  parseMarkdown: () => {
    throw new Error("boom");
  },
}));

import MarkdownText from "../../src/components/MarkdownText";

afterEach(cleanup);

describe("MarkdownText 降级", () => {
  it("解析抛错时整条消息回落纯文本并保留原文", () => {
    const { container } = render(
      <MarkdownText text={"**没解析成功**\n\n`原文`"} onOpenFile={() => {}} />,
    );
    const fallback = container.firstElementChild;
    expect(fallback?.className).toContain("whitespace-pre-wrap");
    expect(fallback?.textContent).toBe("**没解析成功**\n\n`原文`");
  });
});
