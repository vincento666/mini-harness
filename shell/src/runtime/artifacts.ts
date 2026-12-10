import { encodeArtifactPath, kindFromContentType } from "../core/artifacts";
import { request, responseError } from "./http";

export type LoadedArtifact =
  | { kind: "text"; text: string }
  | { kind: "image"; url: string }
  | { kind: "unsupported" };

interface CachedUrl {
  url: string;
  refs: number;
}

const objectUrls = new Map<string, CachedUrl>();

function cacheKey(sessionId: string, path: string): string {
  return `${sessionId}\u0000${path}`;
}

export function artifactPath(sessionId: string, path: string): string {
  return `/sessions/${encodeURIComponent(sessionId)}/artifacts/${encodeArtifactPath(path)}`;
}

/**
 * 已鉴权读取工件：图片走 blob → object URL（同路径复用、引用计数），其余按文本。
 * 415 归为「不支持」；其它非 2xx 抛 ApiError（401 由 http 层归一）。
 */
export async function loadArtifact(
  sessionId: string,
  path: string,
  signal?: AbortSignal,
): Promise<LoadedArtifact> {
  const response = await request(artifactPath(sessionId, path), signal === undefined ? {} : { signal });
  if (response.status === 415) return { kind: "unsupported" };
  if (!response.ok) throw await responseError(response);
  const contentType = response.headers.get("content-type");
  const kind = kindFromContentType(contentType);
  if (kind === "image") {
    const key = cacheKey(sessionId, path);
    const cached = objectUrls.get(key);
    if (cached !== undefined) {
      cached.refs += 1;
      return { kind: "image", url: cached.url };
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    objectUrls.set(key, { url, refs: 1 });
    return { kind: "image", url };
  }
  if (kind === "text") {
    return { kind: "text", text: await response.text() };
  }
  return { kind: "unsupported" };
}

/** 组件卸载/切换时释放图片 object URL；文本读取无副作用。 */
export function releaseArtifact(sessionId: string, path: string): void {
  const key = cacheKey(sessionId, path);
  const cached = objectUrls.get(key);
  if (cached === undefined) return;
  cached.refs -= 1;
  if (cached.refs <= 0) {
    URL.revokeObjectURL(cached.url);
    objectUrls.delete(key);
  }
}
