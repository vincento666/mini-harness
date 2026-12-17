// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import {
  attachmentKindOf,
  decodeUtf8,
  formatBytes,
  MAX_ATTACHMENT_BYTES,
  MAX_IMAGE_EDGE,
  prepareAttachment,
  targetEdge,
  VISION_REQUIRED,
} from "../src/core/attachments";

function textFile(name: string, content: string): File {
  return new File([content], name, { type: "text/plain" });
}

function fakeFile(name: string, bytes: Uint8Array, type = ""): File {
  return {
    name,
    type,
    size: bytes.byteLength,
    arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
  } as unknown as File;
}

describe("formatBytes", () => {
  it("按 B / KB / MB 给一位小数，超过 10 就不留小数", () => {
    expect(formatBytes(980)).toBe("980 B");
    expect(formatBytes(6349)).toBe("6.2 KB");
    expect(formatBytes(60 * 1024)).toBe("60 KB");
    expect(formatBytes(1.4 * 1024 * 1024)).toBe("1.4 MB");
  });
});

describe("attachmentKindOf", () => {
  it("图片、文本、PDF/DOCX 与未知二进制分流", () => {
    expect(attachmentKindOf("shot.PNG", "")).toBe("image");
    expect(attachmentKindOf("a.bin", "image/webp")).toBe("image");
    expect(attachmentKindOf("notes.md", "")).toBe("text");
    expect(attachmentKindOf("data", "application/json")).toBe("text");
    // mime 带参数时按前缀判也要认（内核给的是 `text/plain; charset=utf-8`）。
    expect(attachmentKindOf("data", "text/plain; charset=utf-8")).toBe("text");
    expect(attachmentKindOf("data", "application/json; charset=utf-8")).toBe("text");
    expect(attachmentKindOf("spec.pdf", "application/pdf")).toBe("unsupported");
    expect(attachmentKindOf("plan.docx", "")).toBe("unsupported");
    expect(attachmentKindOf("archive.zip", "application/zip")).toBe("unsupported");
  });
});

describe("targetEdge", () => {
  it("长边超过 2048 才缩放，等比且两边都不为 0", () => {
    expect(targetEdge(1000, 800)).toEqual({ width: 1000, height: 800 });
    expect(targetEdge(4096, 2048)).toEqual({ width: MAX_IMAGE_EDGE, height: 1024 });
    expect(targetEdge(1000, 4096)).toEqual({ width: 500, height: MAX_IMAGE_EDGE });
  });
});

describe("decodeUtf8", () => {
  it("非法字节返回 null，全角中文正常解码", () => {
    expect(decodeUtf8(new TextEncoder().encode("中文 ok"))).toBe("中文 ok");
    expect(decodeUtf8(new Uint8Array([0xff, 0xfe, 0x00]))).toBeNull();
  });
});

describe("prepareAttachment", () => {
  it("图片未开视觉直接拦截并说明去哪里开", async () => {
    const result = await prepareAttachment(textFile("a.png", "x"), {
      vision: false,
      compress: async () => textFile("a.webp", "x"),
    });
    expect(result).toEqual({ ok: false, message: VISION_REQUIRED });
    expect(VISION_REQUIRED).toContain("设置 → 模型服务");
  });

  it("图片压成 WebP 后按压缩结果计大小", async () => {
    const compressed = new File([new Uint8Array(4096)], "a.webp", { type: "image/webp" });
    const result = await prepareAttachment(
      new File([new Uint8Array(64)], "a.png", { type: "image/png" }),
      { vision: true, compress: async () => compressed },
    );
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.attachment.kind).toBe("image");
    expect(result.attachment.compressed).toBe(true);
    expect(result.attachment.file.name).toBe("a.webp");
    expect(result.attachment.size).toBe(4096);
  });

  it("压缩后仍超过 20 MiB 拒绝", async () => {
    const huge = new File([new Uint8Array(8)], "a.webp", { type: "image/webp" });
    Object.defineProperty(huge, "size", { value: MAX_ATTACHMENT_BYTES + 1 });
    const result = await prepareAttachment(textFile("a.png", "x"), {
      vision: true,
      compress: async () => huge,
    });
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.message).toContain("超过 20 MiB 上限");
  });

  it("图片解码失败给可读文案，不抛出", async () => {
    const result = await prepareAttachment(textFile("a.png", "x"), {
      vision: true,
      compress: async () => {
        throw new Error("boom");
      },
    });
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.message).toContain("解码失败");
  });

  it("文本按 UTF-8 严格校验，NUL 与非法字节分别拒绝", async () => {
    const good = await prepareAttachment(fakeFile("notes.txt", new TextEncoder().encode("你好\n")), {
      vision: false,
    });
    expect(good.ok).toBe(true);

    const nul = await prepareAttachment(fakeFile("bin.txt", new Uint8Array([0x61, 0x00, 0x62])), {
      vision: false,
    });
    expect(nul.ok).toBe(false);
    if (nul.ok) return;
    expect(nul.message).toContain("NUL");

    const broken = await prepareAttachment(fakeFile("gbk.txt", new Uint8Array([0xd6, 0xd0])), {
      vision: false,
    });
    expect(broken.ok).toBe(false);
    if (broken.ok) return;
    expect(broken.message).toContain("UTF-8");
  });

  it("PDF/DOCX 一律提示不支持", async () => {
    const pdf = await prepareAttachment(new File(["%PDF"], "spec.pdf"), { vision: true });
    expect(pdf.ok).toBe(false);
    if (pdf.ok) return;
    expect(pdf.message).toContain("不支持 PDF / DOCX");
  });

  it("超过 20 MiB 的文本在解码前就拒绝", async () => {
    const big = fakeFile("big.txt", new Uint8Array(8));
    Object.defineProperty(big, "size", { value: MAX_ATTACHMENT_BYTES + 1 });
    const result = await prepareAttachment(big, { vision: false });
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.message).toContain("超过 20 MiB");
  });
});
