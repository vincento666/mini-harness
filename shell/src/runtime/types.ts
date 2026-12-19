/** `/api` 响应信封与健康检查的已冻结形状（host-api / web-control-plane）。 */

export interface ApiErrorBody {
  error: { code: string; detail: string };
}

import type { ScheduleTask } from "../core/schedules";

export interface HealthCapabilities {
  allow_danger_full_access: boolean;
  allow_auto_approval: boolean;
  max_sessions: number;
  queue_depth: number;
  approval_timeout_seconds: number;
  /** 定时任务上限条数；旧宿主没有该键，壳据此不显示入口。 */
  schedules?: number;
}

export type {
  ScheduleDraft,
  ScheduleKind,
  ScheduleLastRun,
  SchedulePermissions,
  ScheduleRunResult,
  ScheduleTask,
} from "../core/schedules";

export interface ScheduleList {
  schedules: ScheduleTask[];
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
  /** 工具联网权限：不传时宿主按开启处理。 */
  network_access?: boolean;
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
  /** 视觉：模型能否吃图片附件。旧宿主不返回该字段，壳侧按预设默认兜底。 */
  vision?: boolean;
  /** 该 provider 记录里选中的思考强度；空串/缺省是「按模型默认档」。 */
  reasoning_effort?: string;
}

/** `GET /models/efforts`：provider 级兜底 + 模型级实测覆盖（形状定义在 core，runtime 只搬运）。 */
export type { EffortLevels, ModelEffortCatalog } from "../core/model-menu";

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
  /** 视觉勾选；旧宿主不认识该字段时壳侧仍保存在本地设置里。 */
  vision?: boolean;
  /** 思考强度：空串是「按模型默认档」；旧宿主不认识该字段会 400，壳侧按兼容路径重发。 */
  reasoning_effort?: string;
}

/** 上传附件的 201 响应：`id` 是 sha256 hex，其余三键供壳侧核对。 */
export interface AttachmentUploadResponse {
  id: string;
  name: string;
  mime: string;
  bytes: number;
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

/** 宿主发现到的一条技能：`source` 是来源 `SKILL.md` 的路径，`layer` 是它来自哪一层。 */
export interface SkillView {
  name: string;
  description: string;
  source: string;
  layer: string;
  enabled: boolean;
}

export interface SkillList {
  skills: SkillView[];
}

export interface SkillResponse {
  skill: SkillView;
}

/** 详情多带一份剥掉 frontmatter 的正文，按需拉，不进列表。 */
export interface SkillDetailResponse {
  skill: SkillView;
  body: string;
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
