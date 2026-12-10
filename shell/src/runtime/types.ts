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
