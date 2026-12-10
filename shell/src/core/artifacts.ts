/** 工件路径与类型判定：纯词法，不碰 fetch/DOM。 */

const IMAGE_EXTENSIONS = new Set([".png", ".jpg", ".jpeg", ".webp", ".gif"]);

export type ArtifactKind = "image" | "text" | "unsupported";

function extensionOf(path: string): string {
  const base = path.slice(path.lastIndexOf("/") + 1);
  const dot = base.lastIndexOf(".");
  return dot <= 0 ? "" : base.slice(dot).toLowerCase();
}

/** 扩展名决定显示方式；未知扩展名交给端点 415 兜底。 */
export function artifactKind(path: string): ArtifactKind {
  const extension = extensionOf(path);
  if (extension === "") return "unsupported";
  if (IMAGE_EXTENSIONS.has(extension)) return "image";
  return "text";
}

/** 端点返回的 MIME 才能最终定案：主动内容已降级为 text/plain。 */
export function kindFromContentType(contentType: string | null): ArtifactKind {
  const value = (contentType ?? "").toLowerCase();
  if (value === "") return "unsupported";
  if (value.startsWith("image/")) return "image";
  if (value.startsWith("text/")) return "text";
  return "unsupported";
}

/** 工件路径按 `/` 分段逐段编码，保留分隔符。 */
export function encodeArtifactPath(path: string): string {
  return path
    .replace(/\\/g, "/")
    .replace(/^\.\//, "")
    .split("/")
    .filter((segment) => segment !== "")
    .map((segment) => encodeURIComponent(segment))
    .join("/");
}

/** 工件读取失败的逐字文案；401 由全局令牌流程接管。 */
export function artifactErrorText(status: number): string {
  switch (status) {
    case 400:
      return "路径越界";
    case 403:
      return "拒绝访问";
    case 404:
      return "文件不存在";
    case 415:
      return "不支持的类型，在终端打开";
    default:
      return "读取失败";
  }
}

/** 相对工作区路径判定：去掉 `./` 后不能以 `..` 或 `/` 开头。 */
export function isWorkspaceRelative(path: string): boolean {
  const normalized = path.replace(/\\/g, "/").replace(/^\.\//, "");
  if (normalized === "" || normalized.startsWith("/")) return false;
  return !normalized.split("/").includes("..");
}
