import type { ApiErrorBody, Health } from "./types";

export const TOKEN_KEY = "minihns.web.token";

/** 任意 `/api` 请求的 401：全局归一为「回到令牌弹窗并暂停自动重试」。 */
export class UnauthorizedError extends Error {
  constructor() {
    super("unauthorized");
    this.name = "UnauthorizedError";
  }
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly detail: string,
  ) {
    super(`${code}: ${detail}`);
    this.name = "ApiError";
  }
}

function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== "object" || value === null) return false;
  const body = value as Record<string, unknown>;
  const error = body.error;
  if (typeof error !== "object" || error === null) return false;
  const payload = error as Record<string, unknown>;
  return typeof payload.code === "string" && typeof payload.detail === "string";
}

/** 便携包 `start.sh` 把令牌放在 fragment 里：`#token=...`，fragment 不发往服务端。 */
const TOKEN_HASH_PREFIX = "#token=";

/** 一次性读取 `#token=`：写进 localStorage 并从地址栏抹掉，不留在历史与后续请求里。 */
function tokenFromHash(): string | null {
  if (typeof window === "undefined") return null;
  const hash = window.location.hash;
  if (!hash.startsWith(TOKEN_HASH_PREFIX)) return null;
  const token = decodeURIComponent(hash.slice(TOKEN_HASH_PREFIX.length));
  if (token === "") return null;
  localStorage.setItem(TOKEN_KEY, token);
  window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}`);
  return token;
}

export function readToken(): string | null {
  return tokenFromHash() ?? localStorage.getItem(TOKEN_KEY);
}

export function writeToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

/** 唯一出口：同源相对 `/api`，Bearer 来自 localStorage；令牌不进 URL。 */
export async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = readToken();
  if (token !== null) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (response.status === 401) throw new UnauthorizedError();
  return response;
}

/** 非 2xx 归一：优先读错误信封，读不出就只剩状态码。 */
export async function responseError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  if (isApiErrorBody(body)) {
    return new ApiError(response.status, body.error.code, body.error.detail);
  }
  return new ApiError(response.status, "HTTP_ERROR", `HTTP ${response.status}`);
}

export async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(path, init);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as T;
}

export function requestHealth(): Promise<Health> {
  return requestJson<Health>("/health");
}
