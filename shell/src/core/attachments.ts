/** composer 附件的壳侧规则：类型分流、图片准备、文本校验与大小文案。
 *
 * 只做本地准备（必要时降采样/重编码），上传与消息引用由 runtime/controller 负责；
 * 解码与编码可从外部注入，单元测试不碰真实 canvas。
 *
 * 图片策略（与 dsh / π 的实测口径对齐）：png / jpeg / gif / webp 在阈值内原样上传，
 * 只在长边超 2048 或文件超 5 MiB 时才动；动的时候截图类保 PNG、照片类转 JPEG、
 * 原 WebP 保 WebP，并为「模型拒绝该格式」准备一份降级副本。
 */

export const MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024;
/** 一条消息最多引用的附件数（内核上限）。 */
export const MAX_ATTACHMENTS = 4;
/** 图片长边上限：超过就等比缩到 2048。 */
export const MAX_IMAGE_EDGE = 2048;
/** 原图超过 5 MiB 才重新编码：阈值内的字节与用户选的完全一致。 */
export const IMAGE_PROCESS_BYTES = 5 * 1024 * 1024;
export const IMAGE_QUALITY = 0.85;

export type AttachmentKind = "image" | "text";

export type ImageFormat = "png" | "jpeg" | "webp";

export const IMAGE_MIME: Record<ImageFormat, string> = {
  png: "image/png",
  jpeg: "image/jpeg",
  webp: "image/webp",
};

export interface ImageInfo {
  width: number;
  height: number;
}

/** 读宽高：浏览器实现走 `createImageBitmap`，单测注入假实现。 */
export type ImageInspector = (file: File) => Promise<ImageInfo>;

/** 按目标尺寸与格式重编码：浏览器实现走 canvas，单测注入假实现。 */
export type ImageNormalizer = (
  file: File,
  target: ImageInfo & { format: ImageFormat },
) => Promise<File>;

export interface PreparedAttachment {
  /** 主上传文件：阈值内就是用户选的原 File（同一对象、同一字节）。 */
  file: File;
  /** 降级副本：主 WebP → PNG、主 PNG → JPEG；照片类与阈值内原图没有副本。 */
  fallback?: File;
  kind: AttachmentKind;
  /** 上传的字节数（主文件）。 */
  size: number;
  /** 只表示主文件是否被重新编码。 */
  compressed: boolean;
  width?: number;
  height?: number;
}

export type PrepareResult =
  | { ok: true; attachment: PreparedAttachment }
  | { ok: false; message: string };

/** 支持原样上传的图片扩展名；其余「像图片」的格式一律显式拒绝。 */
const IMAGE_EXT = new Set(["png", "jpg", "jpeg", "gif", "webp"]);
const IMAGE_MIMES = new Set(["image/png", "image/jpeg", "image/gif", "image/webp"]);
/** 认得出是不支持的图片格式：给「不支持该图片格式」，不是笼统的「未知文件」。 */
const UNSUPPORTED_IMAGE_EXT = new Set(["bmp", "avif", "svg", "tiff", "tif", "heic", "heif", "ico"]);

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

/** 上传头的名字上限：与内核 `clean_name` 的 120 字符一致。 */
export const ATTACHMENT_NAME_MAX = 120;

/** 头的值只能是可见 ASCII：非 ASCII 字符折成 `-`，路径分隔与控制字符一并去掉。 */
export function asciiAttachmentName(name: string): string {
  const dot = name.lastIndexOf(".");
  const hasExt = dot > 0;
  const stem = (hasExt ? name.slice(0, dot) : name)
    .replace(/[^A-Za-z0-9._-]/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^[-.]+|[-.]+$/g, "");
  const ext = hasExt
    ? name
        .slice(dot + 1)
        .replace(/[^A-Za-z0-9]/g, "")
        .toLowerCase()
    : "";
  const base = stem === "" ? "attachment" : stem;
  return ext === "" ? base : `${base}.${ext}`;
}

/**
 * 主文件的上传头名：有降级副本时在末尾追加 `~fb-<副本 id>-<扩展名>`。
 *
 * 后缀必须整段留在头里（内核按后缀把副本 id 拆成结构化字段），所以先把主名截短到
 * 整串 ≤120：内核的 `clean_name` 会从尾部截断，截掉后缀就等于没有副本。
 */
export function attachmentHeaderName(
  name: string,
  fallback: { id: string; ext: string } | null,
): string {
  const ascii = asciiAttachmentName(name);
  if (fallback === null) return ascii;
  const suffix = `~fb-${fallback.id}-${fallback.ext}`;
  const dot = ascii.lastIndexOf(".");
  const stem = dot > 0 ? ascii.slice(0, dot) : ascii;
  const ext = dot > 0 ? ascii.slice(dot) : "";
  const room = ATTACHMENT_NAME_MAX - suffix.length - ext.length;
  return `${stem.slice(0, Math.max(1, room))}${ext}${suffix}`;
}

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

function baseMime(mime: string): string {
  return mime.split(";")[0]!.trim().toLowerCase();
}

/** PDF/DOCX 单列：需求要求这两种给「不支持」，不是「认不出」。 */
function isOfficeDocument(ext: string): boolean {
  return ext === "pdf" || ext === "docx" || ext === "doc";
}

function isUnsupportedImage(ext: string, mime: string): boolean {
  return UNSUPPORTED_IMAGE_EXT.has(ext) || (mime.startsWith("image/") && !IMAGE_MIMES.has(mime));
}

export function attachmentKindOf(name: string, mime: string): AttachmentKind | "unsupported" {
  const ext = extensionOf(name);
  if (isOfficeDocument(ext)) return "unsupported";
  const base = baseMime(mime);
  if (IMAGE_MIMES.has(base) || IMAGE_EXT.has(ext)) return "image";
  // 认得出是图片、但不是我们收的四种：显式拒绝，绝不落到文本分支（π 的乱码坏法）。
  if (isUnsupportedImage(ext, base)) return "unsupported";
  if (base.startsWith("text/") || base === "application/json" || TEXT_EXT.has(ext)) return "text";
  return "unsupported";
}

export function unsupportedMessage(name: string, mime = ""): string {
  const ext = extensionOf(name);
  if (isOfficeDocument(ext)) {
    return "不支持 PDF / DOCX 附件：请先转成文本或截图再添加";
  }
  if (isUnsupportedImage(ext, baseMime(mime))) {
    return "不支持该图片格式：只接受 PNG / JPEG / GIF / WebP";
  }
  return "不支持的文件类型：只接受图片与 UTF-8 文本文件";
}

export const VISION_REQUIRED =
  "当前模型未开启视觉：在 设置 → 模型服务 里勾选「视觉」后才能添加图片";

/** 等比缩到长边不超过 `MAX_IMAGE_EDGE`；本来就够小则原尺寸。 */
export function targetEdge(width: number, height: number): ImageInfo {
  const long = Math.max(width, height);
  if (long <= MAX_IMAGE_EDGE || long === 0) return { width, height };
  const scale = MAX_IMAGE_EDGE / long;
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
}

/** 只有长边超 2048 或文件超 5 MiB 才需要动；两边都没有就原样上传。 */
export function needsImageProcessing(width: number, height: number, size: number): boolean {
  return Math.max(width, height) > MAX_IMAGE_EDGE || size > IMAGE_PROCESS_BYTES;
}

const SCREENSHOT_HINTS = ["screenshot", "screen shot", "screen-shot", "capture", "截屏", "截图"];

/**
 * 处理后的输出格式：原 WebP 保 WebP；截图类（原 PNG / GIF 或文件名带截图线索）保 PNG；
 * 其余按照片处理转 JPEG。GIF 的动图语义在重编码时本来就丢了，所以归结到截图类。
 */
export function chooseImageFormat(name: string, mime: string): ImageFormat {
  const base = baseMime(mime);
  const ext = extensionOf(name);
  if (base === "image/webp" || ext === "webp") return "webp";
  const lowered = name.toLowerCase();
  if (
    base === "image/png" ||
    base === "image/gif" ||
    ext === "png" ||
    ext === "gif" ||
    SCREENSHOT_HINTS.some((hint) => lowered.includes(hint))
  ) {
    return "png";
  }
  return "jpeg";
}

/** UTF-8 严格解码：非法字节返回 null，不做替换字符。 */
export function decodeUtf8(bytes: Uint8Array): string | null {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return null;
  }
}

const FORMAT_EXT: Record<ImageFormat, string> = { png: "png", jpeg: "jpg", webp: "webp" };

function renamedFor(name: string, format: ImageFormat): string {
  const dot = name.lastIndexOf(".");
  return `${dot <= 0 ? name : name.slice(0, dot)}.${FORMAT_EXT[format]}`;
}

async function inspectImage(file: File): Promise<ImageInfo> {
  const bitmap = await createImageBitmap(file);
  try {
    return { width: bitmap.width, height: bitmap.height };
  } finally {
    bitmap.close();
  }
}

/** canvas 重编码：按目标尺寸画一次，再按目标格式导出；PNG 不传质量参数。 */
async function normalizeImage(
  file: File,
  target: ImageInfo & { format: ImageFormat },
): Promise<File> {
  const bitmap = await createImageBitmap(file);
  try {
    const canvas = document.createElement("canvas");
    canvas.width = target.width;
    canvas.height = target.height;
    const context = canvas.getContext("2d");
    if (context === null) throw new Error("canvas 不可用");
    context.drawImage(bitmap, 0, 0, target.width, target.height);
    const mime = IMAGE_MIME[target.format];
    const blob = await new Promise<Blob | null>((resolve) => {
      canvas.toBlob(resolve, mime, target.format === "png" ? undefined : IMAGE_QUALITY);
    });
    if (blob === null) throw new Error("图片编码失败");
    return new File([blob], renamedFor(file.name, target.format), { type: mime });
  } finally {
    bitmap.close();
  }
}

export interface PrepareOptions {
  /** 当前模型是否勾了视觉：未勾选时图片直接拦截。 */
  vision: boolean;
  /** 单元测试注入假解码器；运行时用 `createImageBitmap`。 */
  inspect?: ImageInspector;
  /** 单元测试注入假编码器；运行时用 canvas。 */
  normalize?: ImageNormalizer;
}

/** 降级副本的格式：WebP→PNG、PNG→JPEG；JPEG 本身没有更通用的替代。 */
function fallbackFormat(format: ImageFormat): ImageFormat | null {
  if (format === "webp") return "png";
  if (format === "png") return "jpeg";
  return null;
}

/** 生成降级副本：失败或仍然超限就放弃副本（主文件照常上传，模型拒绝时由 provider fail-loud）。 */
async function buildFallback(
  file: File,
  edge: ImageInfo,
  format: ImageFormat,
  normalize: ImageNormalizer,
): Promise<File | undefined> {
  const alternative = fallbackFormat(format);
  if (alternative === null) return undefined;
  try {
    const made = await normalize(file, { ...edge, format: alternative });
    return made.size > MAX_ATTACHMENT_BYTES ? undefined : made;
  } catch {
    return undefined;
  }
}

export async function prepareAttachment(
  file: File,
  options: PrepareOptions,
): Promise<PrepareResult> {
  const kind = attachmentKindOf(file.name, file.type);
  if (kind === "unsupported") {
    return { ok: false, message: unsupportedMessage(file.name, file.type) };
  }

  if (kind === "image") {
    if (!options.vision) return { ok: false, message: VISION_REQUIRED };
    let info: ImageInfo;
    try {
      info = await (options.inspect ?? inspectImage)(file);
    } catch {
      return { ok: false, message: `图片「${file.name}」解码失败：文件可能已损坏` };
    }

    if (!needsImageProcessing(info.width, info.height, file.size)) {
      // 阈值内原样上传：同一 File 对象、同一字节、同一文件名与 mime。
      return {
        ok: true,
        attachment: {
          file,
          kind,
          size: file.size,
          compressed: false,
          width: info.width,
          height: info.height,
        },
      };
    }

    const edge = targetEdge(info.width, info.height);
    const format = chooseImageFormat(file.name, file.type);
    const normalize = options.normalize ?? normalizeImage;
    let normalized: File;
    try {
      normalized = await normalize(file, { ...edge, format });
    } catch {
      return { ok: false, message: `图片「${file.name}」解码失败：文件可能已损坏` };
    }
    if (normalized.size > MAX_ATTACHMENT_BYTES) {
      const size = (normalized.size / (1024 * 1024)).toFixed(1);
      return {
        ok: false,
        message: `图片「${file.name}」降采样后仍有 ${size} MiB，超过 20 MiB 上限`,
      };
    }
    const fallback = await buildFallback(file, edge, format, normalize);
    return {
      ok: true,
      attachment: {
        file: normalized,
        fallback,
        kind,
        size: normalized.size,
        compressed: true,
        width: edge.width,
        height: edge.height,
      },
    };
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
