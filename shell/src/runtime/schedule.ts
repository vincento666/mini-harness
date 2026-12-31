/** Schedule API 客户端与 SSE 订阅：同源 `/api/schedule/*`，epoch/revision 头。 */
import { ApiError, request, UnauthorizedError } from "./http";
import { readSse } from "./sse";

export type ScheduleKind = "milestone" | "task" | "time_block"; export type ScheduleStatus = "planned" | "in_progress" | "done"; export type ScheduleScope = "mine" | "team" | "all"; export type ScheduleView = "matrix" | "calendar" | "gantt" | "table" | "board"; export type ScheduleCalMode = "month" | "week" | "timeline";
export interface ScheduleItem { id: string; title: string; kind: ScheduleKind; projectId: string; plainDate?: string | null; endsDate?: string | null; startsAt?: string | null; endsAt?: string | null; stageId?: string | null; status: ScheduleStatus; estimatedMinutes?: number | null; actualMinutes?: number | null; timelineRank?: string | null; assigneeId?: string | null; refTaskId?: string | null; version?: number; schemaVersion?: number; }
export interface ScheduleProject { id: string; title: string; color?: string | null; colorToken?: string | null; version?: number; }
export interface ScheduleStage { id: string; title?: string; name?: string; version?: number; }
export interface ActiveTimer { itemId: string; mode?: string; startedAt?: string; elapsedBeforePauseSeconds?: number; paused?: boolean; }
export interface ScheduleProposalOperation { id: string; type?: string; state: "pending" | "applied" | "rejected"; baseVersion?: number | null; record: ScheduleItem; }
export interface ScheduleProposal { id: string; actor?: string; state: string; operations: ScheduleProposalOperation[]; }
export type ScheduleItemPatch = Partial<Pick<ScheduleItem, "title" | "kind" | "status" | "plainDate" | "endsDate" | "startsAt" | "endsAt" | "estimatedMinutes" | "projectId" | "stageId" | "assigneeId" | "timelineRank">>;
export interface ScheduleItemCreate { id?: string; title: string; kind: ScheduleKind; projectId: string; status?: ScheduleStatus; plainDate?: string | null; endsDate?: string | null; startsAt?: string | null; endsAt?: string | null; estimatedMinutes?: number | null; stageId?: string | null; assigneeId?: string | null; timelineRank?: string | null; refTaskId?: string | null; }
export interface ScheduleState { workspace?: Record<string, unknown> | null; today: string; rangeStart: string; rangeEnd: string; projects: ScheduleProject[]; items: ScheduleItem[]; stages?: ScheduleStage[]; activeTimer?: ActiveTimer | null; }
export interface ScheduleMeta { epoch: string; revision: number; }
export type ScheduleReady = { type: "schedule/ready"; epoch: string; revision: number }; export type ScheduleResync = { type: "schedule/resync"; epoch: string; revision: number; reason?: string };
export interface ScheduleChanged { type: "schedule/changed"; epoch: string; revision: number; entity: string; action: string; id?: string | null; version?: number | null; item?: Partial<ScheduleItem> | null; project?: Partial<ScheduleProject> | null; stage?: Partial<ScheduleStage> | null; workspace?: Record<string, unknown> | null; activeTimer?: ActiveTimer | null; proposal?: ScheduleProposal | null; requiresResync?: boolean; }

async function failure(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const record = typeof body === "object" && body !== null ? (body as Record<string, unknown>) : {};
  const detail = (record.errorDetail ?? record.error) as Record<string, unknown> | undefined;
  if (detail && typeof detail.code === "string" && typeof detail.detail === "string") return new ApiError(response.status, detail.code, detail.detail);
  return new ApiError(response.status, "HTTP_ERROR", `HTTP ${response.status}`);
}
function metaOf(response: Response): ScheduleMeta {
  const revision = Number(response.headers.get("X-Schedule-Revision") ?? "0");
  return { epoch: response.headers.get("X-Schedule-Epoch") ?? "", revision: Number.isFinite(revision) ? revision : 0 };
}
export async function fetchScheduleState(): Promise<ScheduleMeta & { state: ScheduleState }> {
  const response = await request("/schedule/state");
  if (!response.ok) throw await failure(response);
  const raw = (await response.json()) as ScheduleState | { state: ScheduleState };
  return { state: (raw as { state?: ScheduleState }).state ?? (raw as ScheduleState), ...metaOf(response) };
}
export async function fetchScheduleItem(id: string): Promise<ScheduleMeta & { item: ScheduleItem }> {
  const response = await request(`/schedule/items/${encodeURIComponent(id)}`);
  if (!response.ok) throw await failure(response);
  return { item: ((await response.json()) as { item: ScheduleItem }).item, ...metaOf(response) };
}
export async function updateScheduleItem(id: string, patch: ScheduleItemPatch, expectedVersion?: number): Promise<ScheduleMeta & { item: ScheduleItem }> {
  const response = await request(`/schedule/items/${encodeURIComponent(id)}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...patch, ...(expectedVersion === undefined ? {} : { expectedVersion }) }) });
  if (!response.ok) throw await failure(response);
  const raw = (await response.json()) as { item?: ScheduleItem } & Partial<ScheduleItem>;
  return { item: (raw.item ?? raw) as ScheduleItem, ...metaOf(response) };
}
export async function createScheduleItem(body: ScheduleItemCreate): Promise<ScheduleMeta & { item: ScheduleItem }> {
  const response = await request("/schedule/items", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!response.ok) throw await failure(response);
  const raw = (await response.json()) as { item?: ScheduleItem } & Partial<ScheduleItem>;
  return { item: (raw.item ?? raw) as ScheduleItem, ...metaOf(response) };
}
/** 删除一条日程项（单行撤销：新建行撤销时要删掉写出来的条目）。 */
export async function deleteScheduleItem(id: string): Promise<ScheduleMeta & { deleted: boolean; id: string }> {
  const response = await request(`/schedule/items/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (!response.ok) throw await failure(response);
  const raw = (await response.json().catch(() => ({}))) as { deleted?: boolean; id?: string };
  return { deleted: raw.deleted ?? true, id: raw.id ?? id, ...metaOf(response) };
}
export async function fetchPendingProposals(): Promise<ScheduleMeta & { proposals: ScheduleProposal[] }> {
  const response = await request("/schedule/proposals?state=pending");
  if (!response.ok) throw await failure(response);
  return { proposals: ((await response.json()) as { proposals: ScheduleProposal[] }).proposals ?? [], ...metaOf(response) };
}
export async function decideProposal(proposalId: string, operationId: string, action: "approve" | "reject"): Promise<ScheduleMeta & { item: ScheduleItem | null; proposal: ScheduleProposal | null }> {
  const response = await request(`/schedule/proposals/${encodeURIComponent(proposalId)}/operations/${encodeURIComponent(operationId)}/${action}`, { method: "POST" });
  if (!response.ok) throw await failure(response);
  const body = (await response.json()) as { item?: ScheduleItem | null; proposal?: ScheduleProposal | null };
  return { item: body.item ?? null, proposal: body.proposal ?? null, ...metaOf(response) };
}
export async function timerAction(action: "start" | "pause" | "resume" | "stop", itemId?: string): Promise<ScheduleMeta & { activeTimer: ActiveTimer | null; item: ScheduleItem | null }> {
  const response = await request(`/schedule/timer/${action}`, action === "start" ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ itemId, mode: "countdown" }) } : { method: "POST" });
  if (!response.ok) throw await failure(response);
  const body = (await response.json()) as { activeTimer?: ActiveTimer | null; item?: ScheduleItem | null };
  return { activeTimer: body.activeTimer ?? null, item: body.item ?? null, ...metaOf(response) };
}
export interface ScheduleStreamOptions { lastEventId?: string | null; signal: AbortSignal; onReady: (event: ScheduleReady) => void; onChanged: (event: ScheduleChanged) => void; onResync: (event: ScheduleResync) => void; }
export async function subscribeScheduleEvents(options: ScheduleStreamOptions): Promise<void> {
  const headers = new Headers({ Accept: "text/event-stream" });
  if (options.lastEventId) headers.set("Last-Event-ID", options.lastEventId);
  const response = await request("/schedule/events", { headers, signal: options.signal });
  if (!response.ok) throw await failure(response);
  for await (const sse of readSse(response)) {
    let payload: Record<string, unknown>;
    try { payload = JSON.parse(sse.data) as Record<string, unknown>; } catch { continue; }
    const type = sse.event !== "message" ? sse.event : String(payload.type ?? "");
    if (type === "schedule/ready") options.onReady(payload as unknown as ScheduleReady);
    else if (type === "schedule/changed") options.onChanged(payload as unknown as ScheduleChanged);
    else if (type === "schedule/resync") options.onResync(payload as unknown as ScheduleResync);
  }
}
function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) { resolve(); return; }
    const done = () => { clearTimeout(timer); signal.removeEventListener("abort", done); resolve(); };
    const timer = setTimeout(done, ms);
    signal.addEventListener("abort", done);
  });
}
export interface ScheduleConnectOptions extends Omit<ScheduleStreamOptions, "lastEventId"> { lastEventId: () => string | null; onError?: (error: unknown) => void; retryMs?: (attempt: number) => number; }
export async function connectScheduleStream(options: ScheduleConnectOptions): Promise<void> {
  const { lastEventId, onError, retryMs, ...handlers } = options;
  let attempt = 0;
  for (;;) {
    try { await subscribeScheduleEvents({ ...handlers, lastEventId: lastEventId() }); attempt += 1; }
    catch (error) { if (options.signal.aborted) return; if (error instanceof UnauthorizedError) throw error; onError?.(error); attempt += 1; }
    if (options.signal.aborted) return;
    await wait(retryMs ? retryMs(attempt) : Math.min(30000, 1000 * 2 ** Math.min(attempt - 1, 5)), options.signal);
    if (options.signal.aborted) return;
  }
}
export function inScheduleScope(item: ScheduleItem, scope: ScheduleScope): boolean { return scope === "all" || (scope === "team" ? item.projectId !== "personal" : item.projectId === "personal"); }
export function isReview(item: ScheduleItem): boolean { return item.refTaskId !== undefined && item.refTaskId !== null && item.refTaskId !== ""; }
export function scheduleDate(item: ScheduleItem): string | null { return item.plainDate ?? null; }
export function scheduleEndDate(item: ScheduleItem): string { return item.endsDate ?? item.plainDate ?? ""; }
function isoDate(value: Date): string { return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`; }
export function addDays(date: string, days: number): string { const value = new Date(`${date}T00:00:00`); value.setDate(value.getDate() + days); return isoDate(value); }
export function weekStartOf(date: string): string { const value = new Date(`${date}T00:00:00`); value.setDate(value.getDate() - ((value.getDay() + 6) % 7)); return isoDate(value); }
export function minutesOf(time: string | null | undefined): number | null { if (!time) return null; const [h, m] = time.split(":").map(Number); return (h ?? 0) * 60 + (m ?? 0); }
export function addMinutes(time: string, minutes: number): string { const total = Math.min(24 * 60 - 1, Math.max(0, (minutesOf(time) ?? 0) + minutes)); return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`; }
export function itemSnapshot(item: ScheduleItem): ScheduleItemPatch { return { title: item.title, kind: item.kind, status: item.status, plainDate: item.plainDate ?? null, endsDate: item.endsDate ?? null, startsAt: item.startsAt ?? null, endsAt: item.endsAt ?? null, estimatedMinutes: item.estimatedMinutes ?? null, projectId: item.projectId, stageId: item.stageId ?? null }; }
export function formatScheduleCN(date: string | null | undefined): string { if (!date) return "—"; const parts = date.slice(5).split("-"); return `${Number(parts[0])}月${Number(parts[1])}日`; }
export const KIND_LABEL: Record<ScheduleKind, string> = { milestone: "里程碑", task: "任务", time_block: "时间块" };
export const STATUS_LABEL: Record<ScheduleStatus, string> = { planned: "计划中", in_progress: "进行中", done: "已完成" };
export function projectColor(project: ScheduleProject | undefined): string { return project?.color ?? "#6b8afd"; }
