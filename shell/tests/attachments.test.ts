// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";
import {
  attachmentHeaderName,
  attachmentKindOf,
  chooseImageFormat,
  decodeUtf8,
  formatBytes,
  IMAGE_PROCESS_BYTES,
  MAX_ATTACHMENT_BYTES,
  MAX_IMAGE_EDGE,
  needsImageProcessing,
  prepareAttachment,
  targetEdge,
  VISION_REQUIRED,
} from "../src/core/attachments";
import { requestUploadAttachment } from "../src/runtime/controller";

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

function imageFile(name: string, type: string, size: number): File {
  const file = fakeFile(name, new Uint8Array(8), type);
  Object.defineProperty(file, "size", { value: size });
  return file;
}

/** 假的 normalizer：只记录调用并按目标格式造一个 File，不碰 canvas。 */
function recorder() {
  const calls: { width: number; height: number; format: string }[] = [];
  return {
    calls,
    normalize: async (
      _file: File,
      target: { width: number; height: number; format: "png" | "jpeg" | "webp" },
    ) => {
      calls.push({ width: target.width, height: target.height, format: target.format });
      const ext = target.format === "jpeg" ? "jpg" : target.format;
      return new File([new Uint8Array(16)], `out.${ext}`, { type: `image/${target.format}` });
    },
  };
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
  it("只把 png / jpeg / gif / webp 当图片", () => {
    expect(attachmentKindOf("shot.PNG", "")).toBe("image");
    expect(attachmentKindOf("shot.jpg", "image/jpeg")).toBe("image");
    expect(attachmentKindOf("anim.gif", "")).toBe("image");
    expect(attachmentKindOf("a.bin", "image/webp")).toBe("image");
  });

  it("bmp / avif / svg / tiff 是显式不支持，不是图片也不按文本读", () => {
    expect(attachmentKindOf("shot.bmp", "image/bmp")).toBe("unsupported");
    expect(attachmentKindOf("shot.avif", "image/avif")).toBe("unsupported");
    expect(attachmentKindOf("icon.svg", "image/svg+xml")).toBe("unsupported");
    expect(attachmentKindOf("scan.tiff", "image/tiff")).toBe("unsupported");
  });

  it("文本、PDF/DOCX 与未知二进制分流", () => {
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

describe("needsImageProcessing", () => {
  it("长边 >2048 或文件 >5 MiB 才处理，边界值不处理", () => {
    expect(needsImageProcessing(2048, 1000, IMAGE_PROCESS_BYTES)).toBe(false);
    expect(needsImageProcessing(2049, 1000, 1024)).toBe(true);
    expect(needsImageProcessing(1000, 2049, 1024)).toBe(true);
    expect(needsImageProcessing(100, 100, IMAGE_PROCESS_BYTES + 1)).toBe(true);
  });
});

describe("chooseImageFormat", () => {
  it("截图类保 PNG，照片类 JPEG，原 WebP 保 WebP", () => {
    expect(chooseImageFormat("shot.png", "image/png")).toBe("png");
    expect(chooseImageFormat("anim.gif", "image/gif")).toBe("png");
    expect(chooseImageFormat("photo.jpg", "image/jpeg")).toBe("jpeg");
    expect(chooseImageFormat("photo.jpeg", "image/jpeg")).toBe("jpeg");
    expect(chooseImageFormat("sticker.webp", "image/webp")).toBe("webp");
    expect(chooseImageFormat("shot.bin", "image/png")).toBe("png");
    expect(chooseImageFormat("截屏-1.png", "")).toBe("png");
    expect(chooseImageFormat("截图.jpg", "image/jpeg")).toBe("png");
  });

  it("扩展名不可信时靠文件名线索判截图", () => {
    expect(chooseImageFormat("Screenshot 2026-12-18", "application/octet-stream")).toBe("png");
    expect(chooseImageFormat("photo", "application/octet-stream")).toBe("jpeg");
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
      inspect: async () => ({ width: 640, height: 480 }),
      normalize: recorder().normalize,
    });
    expect(result).toEqual({ ok: false, message: VISION_REQUIRED });
    expect(VISION_REQUIRED).toContain("设置 → 模型服务");
  });

  it("阈值内的 PNG 原样上传，不转码也不改名", async () => {
    const original = imageFile("shot.png", "image/png", 200 * 1024);
    const fake = recorder();
    const result = await prepareAttachment(original, {
      vision: true,
      inspect: async () => ({ width: 640, height: 480 }),
      normalize: fake.normalize,
    });

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.attachment.file).toBe(original);
    expect(result.attachment.file.name).toBe("shot.png");
    expect(result.attachment.file.type).toBe("image/png");
    expect(result.attachment.compressed).toBe(false);
    expect(result.attachment.size).toBe(200 * 1024);
    expect(result.attachment.width).toBe(640);
    expect(result.attachment.height).toBe(480);
    expect(fake.calls).toEqual([]);
  });

  it("超大截图降采样后仍是 PNG，并给一份 JPEG 降级副本", async () => {
    const original = imageFile("screenshot.png", "image/png", 8 * 1024 * 1024);
    const fake = recorder();
    const result = await prepareAttachment(original, {
      vision: true,
      inspect: async () => ({ width: 4096, height: 2048 }),
      normalize: fake.normalize,
    });

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.attachment.compressed).toBe(true);
    expect(result.attachment.file.type).toBe("image/png");
    expect(result.attachment.width).toBe(2048);
    expect(result.attachment.height).toBe(1024);
    expect(fake.calls).toEqual([
      { width: 2048, height: 1024, format: "png" },
      { width: 2048, height: 1024, format: "jpeg" },
    ]);
    expect(result.attachment.fallback?.type).toBe("image/jpeg");
  });

  it("过大照片降采样后是 JPEG，没有降级副本", async () => {
    const original = imageFile("photo.jpg", "image/jpeg", 12 * 1024 * 1024);
    const fake = recorder();
    const result = await prepareAttachment(original, {
      vision: true,
      inspect: async () => ({ width: 6000, height: 4000 }),
      normalize: fake.normalize,
    });

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.attachment.file.type).toBe("image/jpeg");
    expect(result.attachment.width).toBe(2048);
    expect(result.attachment.height).toBe(1365);
    expect(result.attachment.fallback).toBeUndefined();
    expect(fake.calls).toEqual([{ width: 2048, height: 1365, format: "jpeg" }]);
  });

  it("原 WebP 保留 WebP，降级副本是 PNG", async () => {
    const original = imageFile("sticker.webp", "image/webp", 1024);
    const fake = recorder();
    const result = await prepareAttachment(original, {
      vision: true,
      inspect: async () => ({ width: 3000, height: 3000 }),
      normalize: fake.normalize,
    });

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.attachment.file.type).toBe("image/webp");
    expect(result.attachment.fallback?.type).toBe("image/png");
    expect(fake.calls.map((call) => call.format)).toEqual(["webp", "png"]);
  });

  it("降采样后仍超过 20 MiB 才拒绝，文案带文件、字节与上限", async () => {
    const original = imageFile("huge.png", "image/png", 30 * 1024 * 1024);
    const result = await prepareAttachment(original, {
      vision: true,
      inspect: async () => ({ width: 4000, height: 3000 }),
      normalize: async (_file, target) => {
        const made = new File([new Uint8Array(8)], `out.${target.format}`, {
          type: `image/${target.format}`,
        });
        Object.defineProperty(made, "size", { value: 21 * 1024 * 1024 });
        return made;
      },
    });

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.message).toContain("huge.png");
    expect(result.message).toContain("21.0 MiB");
    expect(result.message).toContain("20 MiB 上限");
  });

  it("图片解码失败给可读文案，不抛出", async () => {
    const result = await prepareAttachment(imageFile("a.png", "image/png", 64), {
      vision: true,
      inspect: async () => {
        throw new Error("boom");
      },
      normalize: recorder().normalize,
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

  it("PDF/DOCX 与未知图片格式都显式拒绝", async () => {
    const pdf = await prepareAttachment(new File(["%PDF"], "spec.pdf"), { vision: true });
    expect(pdf.ok).toBe(false);
    if (pdf.ok) return;
    expect(pdf.message).toContain("不支持 PDF / DOCX");

    const bmp = await prepareAttachment(imageFile("shot.bmp", "image/bmp", 1024), { vision: true });
    expect(bmp.ok).toBe(false);
    if (bmp.ok) return;
    expect(bmp.message).toContain("不支持该图片格式");
    expect(bmp.message).toContain("PNG / JPEG / GIF / WebP");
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

describe("attachmentHeaderName", () => {
  const fallbackId = "a".repeat(64);

  it("没有副本时就是 ASCII 安全名", () => {
    expect(attachmentHeaderName("截图 1.png", null)).toBe("1.png");
  });

  it("有副本时追加 `~fb-<id>-<ext>`，总长不超过 120", () => {
    const name = `${"a".repeat(200)}.webp`;
    const header = attachmentHeaderName(name, { id: fallbackId, ext: "png" });
    expect(header).toContain(`~fb-${fallbackId}-png`);
    expect(header.length).toBeLessThanOrEqual(120);
    expect(header.endsWith(`~fb-${fallbackId}-png`)).toBe(true);
  });
});

describe("requestUploadAttachment", () => {
  it("先传副本再传主文件，主文件头里带副本 id", async () => {
    const seen: { name: string; type: string }[] = [];
    const ids = ["b".repeat(64), "c".repeat(64)];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (_url: string, init: RequestInit) => {
        const headers = new Headers(init.headers);
        seen.push({
          name: headers.get("X-Attachment-Name") ?? "",
          type: headers.get("Content-Type") ?? "",
        });
        const id = ids[seen.length - 1] ?? "d".repeat(64);
        return new Response(JSON.stringify({ id, name: "x", mime: "image/png", bytes: 1 }), {
          status: 201,
          headers: { "content-type": "application/json" },
        });
      }),
    );
    try {
      const main = imageFile("shot.webp", "image/webp", 1024);
      const fallback = imageFile("shot.png", "image/png", 512);
      const id = await requestUploadAttachment("s1", main, fallback);

      expect(id).toBe(ids[1]);
      expect(seen).toHaveLength(2);
      expect(seen[0]).toEqual({ name: "shot.png", type: "image/png" });
      expect(seen[1]?.type).toBe("image/webp");
      expect(seen[1]?.name).toBe(`shot.webp~fb-${ids[0]}-png`);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("副本上传失败不阻塞主文件", async () => {
    let calls = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        calls += 1;
        if (calls === 1) {
          return new Response(JSON.stringify({ error: { code: "X", detail: "boom" } }), {
            status: 500,
            headers: { "content-type": "application/json" },
          });
        }
        return new Response(
          JSON.stringify({ id: "e".repeat(64), name: "x", mime: "image/webp", bytes: 1 }),
          { status: 201, headers: { "content-type": "application/json" } },
        );
      }),
    );
    try {
      const id = await requestUploadAttachment(
        "s1",
        imageFile("shot.webp", "image/webp", 1024),
        imageFile("shot.png", "image/png", 512),
      );
      expect(id).toBe("e".repeat(64));
      expect(calls).toBe(2);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
