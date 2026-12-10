import { describe, expect, it } from "vitest";
import {
  artifactErrorText,
  artifactKind,
  encodeArtifactPath,
  isWorkspaceRelative,
  kindFromContentType,
} from "../../src/core/artifacts";

describe("artifacts", () => {
  it("按扩展名与 MIME 判类型", () => {
    expect(artifactKind("a/b.png")).toBe("image");
    expect(artifactKind("report.md")).toBe("text");
    expect(artifactKind("blob.bin")).toBe("text");
    expect(artifactKind("noext")).toBe("unsupported");
    expect(kindFromContentType("image/png")).toBe("image");
    expect(kindFromContentType("text/plain; charset=utf-8")).toBe("text");
    expect(kindFromContentType("application/pdf")).toBe("unsupported");
    expect(kindFromContentType(null)).toBe("unsupported");
  });

  it("路径逐段编码且保留分隔符", () => {
    expect(encodeArtifactPath("docs/a b.md")).toBe("docs/a%20b.md");
    expect(encodeArtifactPath("./中文/报告.md")).toBe("%E4%B8%AD%E6%96%87/%E6%8A%A5%E5%91%8A.md");
    expect(encodeArtifactPath("a/b.md")).toBe("a/b.md");
  });

  it("错误文案逐字", () => {
    expect(artifactErrorText(400)).toBe("路径越界");
    expect(artifactErrorText(403)).toBe("拒绝访问");
    expect(artifactErrorText(404)).toBe("文件不存在");
    expect(artifactErrorText(415)).toBe("不支持的类型，在终端打开");
  });

  it("工作区相对路径判定", () => {
    expect(isWorkspaceRelative("a/b.md")).toBe(true);
    expect(isWorkspaceRelative("./a.md")).toBe(true);
    expect(isWorkspaceRelative("../a.md")).toBe(false);
    expect(isWorkspaceRelative("/etc/passwd")).toBe(false);
  });
});
