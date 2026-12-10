import { describe, expect, it } from "vitest";
import { classifyTarget, parseLinks } from "../../src/core/links";

describe("links", () => {
  it("相对路径与行号", () => {
    expect(classifyTarget("docs/a.md#L10")).toEqual({ kind: "file", path: "docs/a.md", line: 10 });
    expect(classifyTarget("./a.md")).toEqual({ kind: "file", path: "a.md", line: null });
  });

  it("外链带协议识别", () => {
    expect(classifyTarget("https://example.com")).toEqual({
      kind: "external",
      href: "https://example.com",
    });
  });

  it("危险协议与裸路径不生成链接", () => {
    expect(parseLinks("[x](javascript:alert(1))")).toEqual([{ kind: "text", text: "[x](javascript:alert(1))" }]);
    expect(parseLinks("[x](data:text/html,hi)")).toEqual([{ kind: "text", text: "[x](data:text/html,hi)" }]);
    expect(parseLinks("docs/a.md")).toEqual([{ kind: "text", text: "docs/a.md" }]);
  });

  it("混合文本切片", () => {
    expect(parseLinks("看[这里](docs/a.md#L2)和[官网](https://x.dev)")).toEqual([
      { kind: "text", text: "看" },
      { kind: "link", label: "这里", target: { kind: "file", path: "docs/a.md", line: 2 }, raw: "[这里](docs/a.md#L2)" },
      { kind: "text", text: "和" },
      { kind: "link", label: "官网", target: { kind: "external", href: "https://x.dev" }, raw: "[官网](https://x.dev)" },
    ]);
  });
});
