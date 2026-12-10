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

export interface CreateSessionResponse {
  session_id: string;
  cursor: number;
}

export interface SendMessageResponse {
  turn_id: string | null;
  cursor: number;
  queued: boolean;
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
