/** composer 附件的壳侧规则：类型分流、图片压缩、文本校验与大小文案。
 *
 * 只做本地准备（压缩/校验），上传与消息引用由 runtime/controller 负责；
 * 压缩函数可从外部注入，单元测试不依赖真实 canvas。
 */

export const MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024;
/** 一条消息最多引用的附件数（内核上限）。 */
export const MAX_ATTACHMENTS = 4;
/** 图片长边上限：超过就等比缩到 2048。 */
export const MAX_IMAGE_EDGE = 2048;
export const IMAGE_QUALITY = 0.85;

export type AttachmentKind = "image" | "text";

export interface PreparedAttachment {
  /** 图片是压缩后的 WebP；文本是原文件。 */
  file: File;
  kind: AttachmentKind;
  /** 上传的字节数（图片取压缩后）。 */
  size: number;
  /** 图片压缩后才有：名称已改成 .webp。 */
  compressed: boolean;
}

export type PrepareResult =
  | { ok: true; attachment: PreparedAttachment }
  | { ok: false; message: string };

const IMAGE_EXT = new Set(["png", "jpg", "jpeg", "webp", "gif", "bmp", "avif"]);
const TEXT_EXT = new Set([
  "txt",
  "md",
  "markdown",
  "json",
  "jsonl",
  "yaml",
  "yml",
  "toml",
  "csv",
  "ts",
  "tsx",
  "js",
  "jsx",
  "py",
  "rs",
  "go",
  "java",
  "c",
  "h",
  "cpp",
  "sh",
  "css",
  "html",
  "xml",
  "log",
  "ini",
  "cfg",
  "sql",
]);

/** 小数位只留一位，`6.2 KB` 这种文案给人看。 */
export function formatBytes(size: number): string {
  if (!Number.isFinite(size) || size < 0) return "0 B";
  if (size < 1024) return `${Math.round(size)} B`;
  const kb = size / 1024;
  if (kb < 1024) return `${kb < 10 ? kb.toFixed(1) : Math.round(kb)} KB`;
  const mb = kb / 1024;
  return `${mb < 10 ? mb.toFixed(1) : Math.round(mb)} MB`;
}

export function extensionOf(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot <= 0 ? "" : name.slice(dot + 1).toLowerCase();
}

/** PDF/DOCX 单列：需求要求这两种给「不支持」，不是「认不出」。 */
function isOfficeDocument(ext: string): boolean {
  return ext === "pdf" || ext === "docx" || ext === "doc";
}

export function attachmentKindOf(name: string, mime: string): AttachmentKind | "unsupported" {
  const ext = extensionOf(name);
  if (isOfficeDocument(ext)) return "unsupported";
  // mime 可能带参数（`text/plain; charset=utf-8`）：按前缀判之前先剥掉。
  const base = mime.split(";")[0]!.trim().toLowerCase();
  if (base.startsWith("image/") || IMAGE_EXT.has(ext)) return "image";
  if (base.startsWith("text/") || base === "application/json" || TEXT_EXT.has(ext)) return "text";
  return "unsupported";
}

export function unsupportedMessage(name: string): string {
  return isOfficeDocument(extensionOf(name))
    ? "不支持 PDF / DOCX 附件：请先转成文本或截图再添加"
    : "不支持的文件类型：只接受图片与 UTF-8 文本文件";
}

export const VISION_REQUIRED =
  "当前模型未开启视觉：在 设置 → 模型服务 里勾选「视觉」后才能添加图片";

/** 等比缩到长边不超过 `MAX_IMAGE_EDGE`；本来就够小则原尺寸。 */
export function targetEdge(width: number, height: number): { width: number; height: number } {
  const long = Math.max(width, height);
  if (long <= MAX_IMAGE_EDGE || long === 0) return { width, height };
  const scale = MAX_IMAGE_EDGE / long;
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}

/** UTF-8 严格解码：非法字节返回 null，不做替换字符。 */
export function decodeUtf8(bytes: Uint8Array): string | null {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return null;
  }
}

function webpName(name: string): string {
  const dot = name.lastIndexOf(".");
  return `${dot <= 0 ? name : name.slice(0, dot)}.webp`;
}

/** canvas 转 WebP：长边 ≤2048、质量 0.85；解不开的图片抛错由调用方转文案。 */
export async function compressImage(file: File): Promise<File> {
  const bitmap = await createImageBitmap(file);
  try {
    const edge = targetEdge(bitmap.width, bitmap.height);
    const canvas = document.createElement("canvas");
    canvas.width = edge.width;
    canvas.height = edge.height;
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("canvas 不可用");
    context.drawImage(bitmap, 0, 0, edge.width, edge.height);
    const blob = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob(resolve, "image/webp", IMAGE_QUALITY);
    });
    if (blob === null) throw new Error("WebP 编码失败");
    return new File([blob], webpName(file.name), { type: "image/webp" });
  } finally {
    bitmap.close();
  }
}

export interface PrepareOptions {
  /** 当前模型是否勾了视觉：未勾选时图片直接拦截。 */
  vision: boolean;
  /** 单元测试注入假压缩器；运行时用 canvas 实现。 */
  compress?: (file: File) => Promise<File>;
}

export async function prepareAttachment(
  file: File,
  options: PrepareOptions,
): Promise<PrepareResult> {
  const kind = attachmentKindOf(file.name, file.type);
  if (kind === "unsupported") return { ok: false, message: unsupportedMessage(file.name) };

  if (kind === "image") {
    if (!options.vision) return { ok: false, message: VISION_REQUIRED };
    let compressed: File;
    try {
      compressed = await (options.compress ?? compressImage)(file);
    } catch {
      return { ok: false, message: `图片「${file.name}」解码失败：文件可能已损坏` };
    }
    if (compressed.size > MAX_ATTACHMENT_BYTES) {
      return {
        ok: false,
        message: `图片「${file.name}」压缩后仍有 ${formatBytes(compressed.size)}，超过 20 MiB 上限`,
      };
    }
    return { ok: true, attachment: { file: compressed, kind, size: compressed.size, compressed: true } };
  }

  if (file.size > MAX_ATTACHMENT_BYTES) {
    return {
      ok: false,
      message: `文件「${file.name}」有 ${formatBytes(file.size)}，超过 20 MiB 上限`,
    };
  }
  let bytes: Uint8Array;
  try {
    bytes = new Uint8Array(await file.arrayBuffer());
  } catch {
    return { ok: false, message: `读不到「${file.name}」的内容，请重新选择` };
  }
  if (bytes.includes(0)) {
    return { ok: false, message: `文本「${file.name}」含 NUL 字节，疑似二进制文件，已拒绝` };
  }
  if (decodeUtf8(bytes) === null) {
    return { ok: false, message: `文本「${file.name}」不是有效的 UTF-8，请另存为 UTF-8 后重试` };
  }
  return { ok: true, attachment: { file, kind, size: file.size, compressed: false } };
}
