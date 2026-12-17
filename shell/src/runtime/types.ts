/** `/api` 响应信封与健康检查的已冻结形状（host-api / web-control-plane）。 */

export interface ApiErrorBody {
  error: { code: string; detail: string };
}

export interface HealthCapabilities {
  allow_danger_full_access: boolean;
  allow_auto_approval: boolean;
  max_sessions: number;
  queue_depth: number;
  approval_timeout_seconds: number;
}

export interface Health {
  protocol: number;
  sessions?: number;
  features?: string[];
  capabilities?: HealthCapabilities;
}

export type SessionStatus = "running" | "idle" | "ended";

export interface SessionEntry {
  session_id: string;
  title: string;
  status: SessionStatus;
  workspace: string;
  created_at: string;
  last_seq: number;
  turns: number;
  parent_session_id: string | null;
  depth: number;
}

export interface SessionList {
  sessions: SessionEntry[];
}

export interface CreateSessionBody {
  workspace?: string;
  provider?: string;
  /** 引用宿主存的 provider（token 与端点都在宿主侧）；与端点四项互斥。 */
  provider_id?: string;
  fixture?: string;
  base_url?: string;
  model?: string;
  api_key_env?: string;
  proxy?: string;
  append_system_prompt?: string;
  sandbox?: string;
  approval?: string;
  max_steps?: number;
  window?: number;
  reserve?: number;
}

/** 宿主侧的一条 provider：token 永远只有 `has_token`，没有原文。 */
export interface ProviderView {
  id: string;
  mode: "preset" | "custom";
  preset: string;
  provider: string;
  base_url: string;
  model: string;
  proxy: string;
  has_token: boolean;
  default: boolean;
  /** 自定义端点：显式跳过证书校验；默认 false。 */
  allow_insecure_tls?: boolean;
  /** 自定义端点：CA 证书路径；有值时优先用它。 */
  ca_bundle?: string;
  /** 思考强度；空串 = 跟随会话默认。 */
  reasoning_effort?: string;
}

export interface ProviderList {
  providers: ProviderView[];
  default_provider_id: string | null;
}

export interface ProviderSaveResponse {
  provider: ProviderView;
  default_provider_id: string | null;
}

export interface ProviderModelsResponse {
  provider: ProviderView;
  models: string[];
  source: "remote" | "static";
  detail: string | null;
}

export interface ProviderInput {
  id?: string;
  mode: "preset" | "custom";
  preset?: string;
  base_url?: string;
  model?: string;
  /** 省略或留空 = 沿用宿主里已有的 token，不回显也不重填。 */
  token?: string;
  proxy?: string;
  /** 只有自定义端点接受这两项；打开即跳过证书校验，CA 有值时优先用 CA。 */
  allow_insecure_tls?: boolean;
  ca_bundle?: string;
  /** 思考强度；省略 = 跟随会话默认。 */
  reasoning_effort?: string;
}

export interface CreateSessionResponse {
  session_id: string;
  cursor: number;
}

export interface SendMessageResponse {
  turn_id: string | null;
  cursor: number;
  queued: boolean;
}

/** 宿主用首条消息另发一次模型请求总结标题；失败时回派生标题（`generated: false`）。 */
export interface GenerateTitleResponse {
  title: string;
  generated: boolean;
}

export interface CommandEntry {
  name: string;
  description: string;
}

export interface CommandList {
  commands: CommandEntry[];
}

export interface CommandResponse {
  queued?: boolean;
  turn_id?: string | null;
  cursor: number;
  ok?: boolean;
  output?: string;
}

export interface CancelResponse {
  cancelled: boolean;
}

export interface AcceptedResponse {
  ok?: boolean;
  accepted?: boolean;
  cursor?: number;
}
