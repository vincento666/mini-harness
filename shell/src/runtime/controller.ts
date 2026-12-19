import { asciiAttachmentName, attachmentHeaderName } from "../core/attachments";
import {
  backoffSeconds,
  connectionEnded,
  connectionLive,
  connectionLost,
  initialConnection,
  type ConnectionState,
} from "../core/connection";
import {
  isSnapshot,
  isStreamEnd,
  parseFrame,
  type EventRecord,
  type Frame,
  type Snapshot,
} from "../core/events";
import type { ApprovalMode, SandboxLevel } from "../core/permission";
import { ApiError, request, requestJson, responseError, UnauthorizedError } from "./http";
import { readSse } from "./sse";
import type {
  AcceptedResponse,
  AttachmentUploadResponse,
  CancelResponse,
  CommandList,
  CommandResponse,
  CreateSessionBody,
  CreateSessionResponse,
  GenerateTitleResponse,
  ModelEffortCatalog,
  ProviderInput,
  ProviderList,
  ProviderModelsResponse,
  ProviderSaveResponse,
  ScheduleDraft,
  ScheduleList,
  ScheduleTask,
  SendMessageResponse,
  SessionEntry,
  SessionList,
  SkillDetailResponse,
  SkillList,
  SkillResponse,
} from "./types";

export async function listSessions(): Promise<SessionEntry[]> {
  const body = await requestJson<SessionList>("/sessions");
  return body.sessions;
}

export function requestCreateSession(body: CreateSessionBody): Promise<CreateSessionResponse> {
  return requestJson<CreateSessionResponse>("/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function requestDeleteSession(sessionId: string): Promise<SessionEntry> {
  return requestJson<SessionEntry>(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

/** 已结束会话续聊：宿主同进程置回 idle，跨重启从日志重装配。 */
export function requestResume(sessionId: string): Promise<SessionEntry> {
  return requestJson<SessionEntry>(`/sessions/${encodeURIComponent(sessionId)}/resume`, {
    method: "POST",
  });
}

/** 会话内切换模型：返回解析后的生效值；真正的生效在下一个轮边界（`applies`）。 */
export interface SwitchModelResponse {
  selection: {
    provider: string;
    model: string | null;
    base_url: string | null;
    api_key_env: string | null;
    window: number;
    reserve: number;
    /** 生效的思考强度；null 是「这个模型没有强度开关」。 */
    reasoning_effort: string | null;
  };
  /** 请求的档位不被模型支持时，宿主在这里显式说明降级（不静默吞掉）。 */
  degraded: { requested: string; applied: string | null } | null;
  applies: "next_turn";
  cursor: number;
}

export function requestSwitchModel(
  sessionId: string,
  body: Record<string, unknown>,
): Promise<SwitchModelResponse> {
  return requestJson<SwitchModelResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/model`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
}

/** 思考强度的只读目录：菜单按它渲染「推理等级」列（模型级优先）。 */
export function listModelEfforts(): Promise<ModelEffortCatalog> {
  return requestJson<ModelEffortCatalog>("/models/efforts");
}

/** 会话内切换围栏两条轴：生效在下一个轮边界（`applies`）。 */
export interface SwitchPermissionResponse {
  permission: { sandbox: SandboxLevel; approval: ApprovalMode };
  applies: "next_turn";
  cursor: number;
}

export function requestSwitchPermission(
  sessionId: string,
  body: { sandbox: SandboxLevel; approval: ApprovalMode },
): Promise<SwitchPermissionResponse> {
  return requestJson<SwitchPermissionResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/permission`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
}

export function requestSendMessage(
  sessionId: string,
  content: string,
  attachmentIds: readonly string[] = [],
): Promise<SendMessageResponse> {
  const body: Record<string, unknown> = { content };
  // 只在真有附件时带字段：没有附件的请求体保持原样。
  if (attachmentIds.length > 0) body.attachments = attachmentIds;
  return requestJson<SendMessageResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
}

/**
 * 上传一个附件到宿主，返回宿主侧附件 id（发消息时用它引用）。
 *
 * 契约为裸字节：body 就是文件本身，文件名走必填头 `X-Attachment-Name`（内核取 basename，
 * 不做百分号解码），因此这里发 ASCII 安全名；中文展示名由壳侧自己保留。
 * 带降级副本时先传副本（失败不阻塞），再把副本 id 写进主文件的头名后缀。
 */
export async function requestUploadAttachment(
  sessionId: string,
  file: File,
  fallback?: File,
): Promise<string> {
  let pointer: { id: string; ext: string } | null = null;
  if (fallback !== undefined) {
    try {
      const id = await postAttachment(sessionId, fallback, asciiAttachmentName(fallback.name));
      pointer = { id, ext: FALLBACK_EXT[fallback.type] ?? "png" };
    } catch {
      // 副本只是模型拒绝时的兜底：传不上去就不带指针，主文件照常上传。
      pointer = null;
    }
  }
  return postAttachment(sessionId, file, attachmentHeaderName(file.name, pointer));
}

/** 降级副本的 mime → 头后缀里的扩展名（内核按扩展名还原副本 mime）。 */
const FALLBACK_EXT: Record<string, string> = {
  "image/png": "png",
  "image/jpeg": "jpg",
  "image/webp": "webp",
  "image/gif": "gif",
};

async function postAttachment(sessionId: string, file: File, headerName: string): Promise<string> {
  const response = await request(`/sessions/${encodeURIComponent(sessionId)}/attachments`, {
    method: "POST",
    headers: {
      "Content-Type": file.type === "" ? "application/octet-stream" : file.type,
      "X-Attachment-Name": headerName,
    },
    body: file,
  });
  if (!response.ok) throw await responseError(response);
  const body = (await response.json()) as AttachmentUploadResponse;
  if (typeof body.id !== "string" || body.id === "") {
    throw new ApiError(200, "ATTACHMENT_INVALID", "上传响应里没有附件 id");
  }
  return body.id;
}

/** 首条消息之后让宿主用模型总结标题；失败/超时宿主回派生标题（`generated: false`）。 */
export function requestGenerateTitle(sessionId: string): Promise<GenerateTitleResponse> {
  return requestJson<GenerateTitleResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/title`,
    { method: "POST" },
  );
}

/** 宿主侧的 provider 面：token 只在宿主，响应只有 `has_token`。 */
export function listProviders(): Promise<ProviderList> {
  return requestJson<ProviderList>("/providers");
}

export function saveProvider(input: ProviderInput): Promise<ProviderSaveResponse> {
  return requestJson<ProviderSaveResponse>("/providers", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export function removeProvider(
  providerId: string,
): Promise<{ deleted: string; default_provider_id: string | null }> {
  return requestJson<{ deleted: string; default_provider_id: string | null }>(
    `/providers/${encodeURIComponent(providerId)}`,
    { method: "DELETE" },
  );
}

export function requestProviderModels(providerId: string): Promise<ProviderModelsResponse> {
  return requestJson<ProviderModelsResponse>(
    `/providers/${encodeURIComponent(providerId)}/models`,
    { method: "POST" },
  );
}

export function setProviderDefault(
  providerId: string,
  model?: string,
): Promise<ProviderSaveResponse> {
  return requestJson<ProviderSaveResponse>(
    `/providers/${encodeURIComponent(providerId)}/default`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(model === undefined ? {} : { model }),
    },
  );
}
export async function listCommands(sessionId: string): Promise<CommandList> {
  return requestJson<CommandList>(`/commands?session_id=${encodeURIComponent(sessionId)}`);
}

/** 技能目录：宿主每次调用都重新扫盘，所以「重新扫描」就是再调一次这里。 */
export function listSkills(): Promise<SkillList> {
  return requestJson<SkillList>("/skills");
}

export function patchSkill(name: string, enabled: boolean): Promise<SkillResponse> {
  return requestJson<SkillResponse>(`/skills/${encodeURIComponent(name)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled }),
  });
}

/** 单条技能的详情（正文按需拉，不进列表）。 */
export function getSkill(name: string): Promise<SkillDetailResponse> {
  return requestJson<SkillDetailResponse>(`/skills/${encodeURIComponent(name)}`);
}

/** 导入技能包：请求体是文件字节，层级与覆盖走请求头；宿主按 zip 结构识别（不看扩展名）。 */
export interface SkillImportInput {
  file: File;
  layer: "user" | "project";
  overwrite?: boolean;
}

export function importSkill(input: SkillImportInput): Promise<SkillResponse> {
  return requestJson<SkillResponse>("/skills/import", {
    method: "POST",
    headers: {
      "Content-Type": "application/octet-stream",
      "X-Skill-Layer": input.layer,
      "X-Skill-Overwrite": input.overwrite === true ? "true" : "false",
    },
    body: input.file,
  });
}

export function requestCommand(
  sessionId: string,
  name: string,
  args: string,
): Promise<CommandResponse> {
  return requestJson<CommandResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/commands`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, arguments: args }),
    },
  );
}

export function requestCancel(sessionId: string): Promise<CancelResponse> {
  return requestJson<CancelResponse>(`/sessions/${encodeURIComponent(sessionId)}/cancel`, {
    method: "POST",
  });
}

export function requestApproval(
  sessionId: string,
  toolCallId: string,
  decision: "approve" | "deny",
): Promise<AcceptedResponse> {
  return requestJson<AcceptedResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/approvals/${encodeURIComponent(toolCallId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    },
  );
}

export function requestAnswer(
  sessionId: string,
  questionId: string,
  answer: string,
): Promise<AcceptedResponse> {
  return requestJson<AcceptedResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer }),
    },
  );
}

/**
 * 第一段：`?snapshot=1` 只取首帧 snapshot，拿到即关闭连接。
 * 失败或无首帧返回 `null`，由调用方直接开第二段。
 */
export async function loadSnapshot(
  sessionId: string,
  signal: AbortSignal,
): Promise<Snapshot | null> {
  const inner = new AbortController();
  const abort = () => inner.abort();
  if (signal.aborted) return null;
  signal.addEventListener("abort", abort);
  try {
    const response = await request(
      `/sessions/${encodeURIComponent(sessionId)}/events?snapshot=1`,
      { headers: { Accept: "text/event-stream" }, signal: inner.signal },
    );
    if (!response.ok) throw await responseError(response);
    for await (const sse of readSse(response)) {
      if (sse.event !== "snapshot") continue;
      try {
        const payload: unknown = JSON.parse(sse.data);
        return isSnapshot(payload) ? payload : null;
      } catch {
        return null;
      }
    }
    return null;
  } finally {
    signal.removeEventListener("abort", abort);
    inner.abort();
  }
}

export interface EventStreamOptions {
  signal: AbortSignal;
  /** 追平后重连带 `Last-Event-ID`；首连传 `null`（无游标，从 seq=0 开始）。 */
  lastEventId?: number | null;
  onOpen?: () => void;
  onFrame: (frame: Frame) => void;
  onEnd: (reason: string, code: string | null) => void;
}

/**
 * 第二段：唯一的 durable 全量回放与直播连接。URL 不带 `from`
 * （宿主 `?from=N` 是排他的，`from=0` 会丢 `seq=0`）。
 */
export async function openEventStream(
  sessionId: string,
  options: EventStreamOptions,
): Promise<void> {
  const headers = new Headers({ Accept: "text/event-stream" });
  if (options.lastEventId !== undefined && options.lastEventId !== null) {
    headers.set("Last-Event-ID", String(options.lastEventId));
  }
  const response = await request(`/sessions/${encodeURIComponent(sessionId)}/events`, {
    headers,
    signal: options.signal,
  });
  if (!response.ok) throw await responseError(response);
  options.onOpen?.();
  for await (const sse of readSse(response)) {
    const frame = parseFrame(sse.id, sse.event, sse.data);
    if (frame === null) continue;
    if (frame.kind === "durable") {
      options.onFrame(frame);
      continue;
    }
    if (frame.type === "stream/end") {
      const payload = isStreamEnd(frame.data) ? frame.data : { reason: "error" };
      options.onEnd(payload.reason, payload.code ?? null);
      return;
    }
  }
  throw new Error("事件流已断开");
}

function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) {
      resolve();
      return;
    }
    const done = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", done);
      resolve();
    };
    const timer = setTimeout(done, ms);
    signal.addEventListener("abort", done);
  });
}

/**
 * 已结束会话的有限只读回放：`?from=0` 对 `/history/events` 是含 0 的，
 * 读完 `stream/end` 就停；MUST NOT 连活流、`/resume` 或 `/messages`。
 */
export interface HistoryReplayOptions {
  signal: AbortSignal;
  onFrame: (frame: Frame) => void;
  onConnection: (state: ConnectionState) => void;
}

/**
 * 原始事件日志导出：读 `/history/events?from=0` 的整份 durable 记录，读完
 * `stream/end` 即止。与 `replayHistory` 共用端点，但不碰当前活流/游标/回放状态。
 */
export async function fetchHistoryRecords(
  sessionId: string,
  signal: AbortSignal,
): Promise<EventRecord[]> {
  const response = await request(
    `/sessions/${encodeURIComponent(sessionId)}/history/events?from=0`,
    { headers: { Accept: "text/event-stream" }, signal },
  );
  if (!response.ok) throw await responseError(response);
  const records: EventRecord[] = [];
  let ended = false;
  for await (const sse of readSse(response)) {
    const frame = parseFrame(sse.id, sse.event, sse.data);
    if (frame === null) continue;
    if (frame.kind === "durable") {
      records.push(frame.record);
      continue;
    }
    if (frame.type === "stream/end") {
      ended = true;
      break;
    }
  }
  if (!ended) throw new Error("history stream ended without stream/end");
  return records;
}

export async function replayHistory(
  sessionId: string,
  options: HistoryReplayOptions,
): Promise<void> {
  const response = await request(
    `/sessions/${encodeURIComponent(sessionId)}/history/events?from=0`,
    { headers: { Accept: "text/event-stream" }, signal: options.signal },
  );
  if (!response.ok) throw await responseError(response);
  options.onConnection(connectionLive(initialConnection));
  for await (const sse of readSse(response)) {
    const frame = parseFrame(sse.id, sse.event, sse.data);
    if (frame === null) continue;
    if (frame.kind === "durable") {
      options.onFrame(frame);
      continue;
    }
    if (frame.type === "stream/end") {
      const payload = isStreamEnd(frame.data) ? frame.data : { reason: "error" };
      options.onConnection(
        connectionEnded(initialConnection, payload.reason, payload.code ?? null),
      );
      return;
    }
  }
}

export interface LiveSessionOptions {
  signal: AbortSignal;
  /** 当前已处理到的最大 seq；null 表示还没有 durable 帧。 */
  cursor: () => number | null;
  onFrame: (frame: Frame) => void;
  onConnection: (state: ConnectionState) => void;
}

/**
 * 活会话的唯一连接循环：首连无游标；中断后按 `Last-Event-ID` 续读，
 * 退避 1/2/4…30s；收到 `stream/end` 即终态返回，不重连。
 */
export async function connectLiveSession(
  sessionId: string,
  options: LiveSessionOptions,
): Promise<void> {
  let state = initialConnection;
  let attempt = 0;
  options.onConnection(state);
  for (;;) {
    let ended = false;
    try {
      await openEventStream(sessionId, {
        signal: options.signal,
        lastEventId: attempt === 0 ? null : options.cursor(),
        onOpen: () => {
          attempt = 0;
          state = connectionLive(state);
          options.onConnection(state);
        },
        onFrame: options.onFrame,
        onEnd: (reason, code) => {
          ended = true;
          state = connectionEnded(state, reason, code);
          options.onConnection(state);
        },
      });
      if (ended) return;
      throw new Error("事件流结束但未收到 stream/end");
    } catch (error) {
      if (options.signal.aborted) return;
      if (error instanceof UnauthorizedError) throw error;
      attempt += 1;
      state = connectionLost(state);
      options.onConnection(state);
      await wait(backoffSeconds(state.failures) * 1000, options.signal);
      if (options.signal.aborted) return;
    }
  }
}

/** 列表轮询是副作用：只在页面可见时跑，返回停止函数。 */
export function watchSessions(run: () => void, intervalMs = 5000): () => void {
  const timer = window.setInterval(() => {
    if (!document.hidden) run();
  }, intervalMs);
  return () => window.clearInterval(timer);
}

export async function listSchedules(): Promise<ScheduleTask[]> {
  const body = await requestJson<ScheduleList>("/schedules");
  return Array.isArray(body.schedules) ? body.schedules : [];
}

export function createSchedule(draft: ScheduleDraft): Promise<ScheduleTask> {
  return requestJson<ScheduleTask>("/schedules", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(draft),
  });
}

export function patchSchedule(
  id: string,
  patch: Partial<ScheduleDraft> & { enabled?: boolean },
): Promise<ScheduleTask> {
  return requestJson<ScheduleTask>(`/schedules/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
}

export async function deleteSchedule(id: string): Promise<void> {
  const response = await request(`/schedules/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (!response.ok) throw await responseError(response);
}
