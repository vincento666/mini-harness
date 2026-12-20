import { create } from "zustand";
import {
  initialConnection,
  type ConnectionState,
} from "../core/connection";
import type { EventRecord, Frame } from "../core/events";
import { attentionEvents, attentionSnapshot, type AttentionSnapshot } from "../core/notify";
import { reconcilePending, type PendingMessage } from "../core/pending";
import type { ApprovalMode, PermissionAxes, SandboxLevel } from "../core/permission";
import { initialProjection, reduceMany, type ProjectionState } from "../core/reduce";
import { snapshotRows, type Baseline } from "../core/transcript";
import {
  classifyCreateError,
  normalizePath,
  planSessionBody,
  removeWorkspace as removeWorkspaceFromState,
  upsertWorkspace,
  type Preset,
  type Workspace,
  type WorkspaceDefaults,
  type WorkspaceState,
} from "../core/workspaces";
import { isProviderConfigured } from "../core/provider-presets";
import {
  connectLiveSession,
  fetchHistoryRecords,
  listCommands,
  importSkill as importSkillRequest,
  listModelEfforts,
  listProviders,
  listSessions,
  listSkills,
  loadSnapshot,
  patchSkill,
  removeProvider as removeProviderRequest,
  replayHistory,
  requestAnswer,
  requestApproval,
  requestCancel,
  requestCommand,
  requestCreateSession,
  requestDeleteSession,
  requestGenerateTitle,
  requestProviderModels,
  requestResume,
  requestSendMessage,
  requestSwitchModel,
  requestSwitchPermission,
  requestUploadAttachment,
  createSchedule as createScheduleRequest,
  deleteSchedule as deleteScheduleRequest,
  listSchedules,
  patchSchedule as patchScheduleRequest,
  saveProvider as saveProviderRequest,
  setProviderDefault,
  type SkillImportInput,
  type SwitchModelResponse,
  watchSessions as watchSessionPolling,
} from "../runtime/controller";
import { startClock } from "../runtime/clock";
import { createNotifier, notificationPermission, pageIsOnTop } from "../runtime/attention";
import { startReplayTicks, type ReplaySpeed } from "../runtime/replay";
import {
  ApiError,
  clearToken,
  readToken,
  requestHealth,
  UnauthorizedError,
  writeToken,
} from "../runtime/http";
import { loadRightRail, loadSettings, loadWorkspaces, saveRightRail, saveSettings, saveWorkspaces, type RightRailTab, type Settings } from "../runtime/prefs";
import type {
  CommandEntry,
  CreateSessionBody,
  Health,
  ModelEffortCatalog,
  ProviderInput,
  ProviderModelsResponse,
  ProviderView,
  ScheduleDraft,
  ScheduleTask,
  SessionEntry,
  SkillView,
} from "../runtime/types";

export type AppPhase = "checking" | "no-token" | "ready" | "incompatible" | "error";

export type SendResult = "sent" | "queued" | "busy" | "error" | "no-session";

/** 技能导入的三态：成功带回实际落位，冲突单列，错误带用户文案。 */
export type SkillImportResult =
  | { status: "ok"; skill: SkillView }
  | { status: "conflict"; message: string }
  | { status: "error"; message: string };

export interface ReplayState {
  active: boolean;
  /** 当前重演到的 seq（含）；未开始时为 null。 */
  cursor: number | null;
  speed: ReplaySpeed;
}

const initialReplay: ReplayState = { active: false, cursor: null, speed: 1 };

function messageOf(error: unknown): string {
  if (error instanceof ApiError) return `${error.code}: ${error.detail}`;
  return "请求失败";
}

/** 导入失败的用户文案：内部码只做分支，绝不拼进展示文本。 */
function skillImportMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "SKILL_TOO_LARGE") {
      return "技能包超过 8 MiB；请删掉不必要的大文件后重试。";
    }
    return error.detail;
  }
  return "导入失败，请重试。";
}

/**
 * 保存 provider：内核还没加 `vision` 字段时宿主会按「不认识的字段」400 拒收。
 * 这种情形去掉该字段重发一次——勾选已经记在壳侧设置里，不能因此整条保存失败。
 */
async function saveProviderCompat(
  input: ProviderInput,
): Promise<Awaited<ReturnType<typeof saveProviderRequest>>> {
  try {
    return await saveProviderRequest(input);
  } catch (error) {
    const rejectedVision =
      input.vision !== undefined &&
      error instanceof ApiError &&
      error.code === "INVALID_ARGUMENT" &&
      error.detail.includes("vision");
    if (!rejectedVision) throw error;
    const rest: ProviderInput = { ...input };
    delete rest.vision;
    return saveProviderRequest(rest);
  }
}

/** 同一时刻只有一条会话连接；换会话或关闭时先中断旧连接。 */
let activeStream: AbortController | null = null;
let stopClock: (() => void) | null = null;
let stopReplayTimer: (() => void) | null = null;
/** 列表请求序号：轮询与删除后的刷新并发时，只允许最新一次结果落地。 */
let sessionsRequest = 0;
/** 每个会话至多一个在途恢复请求：切走再切回同一会话也复用，不发第二个 POST。 */
const resumeTasks = new Map<string, Promise<ResumeResult>>();
type ResumeResult = "ok" | "busy" | "not-found" | "error" | "no-session";
/** 静默基线：打开会话时的快照 last_seq；null 表示本轮不通知（历史回放或无快照）。 */
let notifyBaselineSeq: number | null = null;
/** 上一次已读的关注状态；用于对新帧做差量，避免历史重放成新通知。 */
let attentionSeen: AttentionSnapshot | null = null;
/** 本页由壳自己新建的会话：标题请求只替这些会话发，不给历史/外部会话添模型调用。 */
const shellCreatedSessions = new Set<string>();

/** 只有这几类 durable 帧会改变待决/轮尾，避免每个 assistant/chunk 全量重扫。 */
const ATTENTION_FRAME_TYPES = new Set([
  "approval/request",
  "approval/response",
  "question/asked",
  "question/answered",
  "tool/result",
  "turn/end",
]);

function stopStream(): void {
  activeStream?.abort();
  activeStream = null;
  stopClock?.();
  stopClock = null;
  discardQueuedFrames();
}

/**
 * 流式帧合并（UAT-Bug9）：一次长思考会落下成百上千条 `assistant/chunk`，
 * 逐帧落投影会让画布每来一条就整棵重算、整表重渲，主线程被钉死。
 * 这里先把帧攒起来，按动画帧（浏览器）或立即（无 rAF 的测试环境）合批落一次。
 *
 * 只挂 rAF 不够：窗口被遮挡或标签页在后台时 rAF 不回调，帧会一路攒到恢复那一刻
 * 一次性落出来（用户看到的是「卡死然后突然整段输出」）。所以再加一道墙钟上界。
 */
const FLUSH_MAX_DELAY_MS = 100;

let frameQueue: Frame[] = [];
let frameQueueOwner: AbortController | null = null;
let frameFlushHandle: number | null = null;
let frameFlushTimer: ReturnType<typeof setTimeout> | null = null;

function runFrameFlush(): void {
  if (frameFlushHandle !== null && typeof cancelAnimationFrame === "function") {
    cancelAnimationFrame(frameFlushHandle);
  }
  frameFlushHandle = null;
  if (frameFlushTimer !== null) {
    clearTimeout(frameFlushTimer);
    frameFlushTimer = null;
  }
  const frames = frameQueue;
  frameQueue = [];
  if (frames.length > 0) useAppStore.getState().applyFrames(frames);
}

function scheduleFrameFlush(): void {
  if (frameFlushHandle !== null || frameFlushTimer !== null) return;
  if (typeof requestAnimationFrame !== "function") {
    runFrameFlush();
    return;
  }
  frameFlushHandle = requestAnimationFrame(runFrameFlush);
  frameFlushTimer = setTimeout(runFrameFlush, FLUSH_MAX_DELAY_MS);
}

function enqueueFrame(owner: AbortController, frame: Frame): void {
  if (frameQueueOwner !== owner) {
    frameQueue = [];
    frameQueueOwner = owner;
  }
  frameQueue.push(frame);
  scheduleFrameFlush();
}

/** 换会话/断流：队列里属于旧连接的帧一律作废，不得落到新会话的投影上。 */
function discardQueuedFrames(): void {
  if (frameFlushHandle !== null && typeof cancelAnimationFrame === "function") {
    cancelAnimationFrame(frameFlushHandle);
  }
  frameFlushHandle = null;
  if (frameFlushTimer !== null) {
    clearTimeout(frameFlushTimer);
    frameFlushTimer = null;
  }
  frameQueue = [];
  frameQueueOwner = null;
}

/** 主会话区三个页签：标题栏（画布外）与画布共用同一份状态。 */
export type CanvasTab = "conversation" | "events" | "trajectory";

interface AppState {
  phase: AppPhase;
  health: Health | null;
  tokenInvalid: boolean;
  error: string | null;
  sessions: SessionEntry[];
  /** 首次列表请求是否已有结果（成功或失败）；用于区分「加载中」与「确实为空」。 */
  sessionsLoaded: boolean;
  sessionsError: string | null;
  /** 宿主侧 provider（token 只有 `has_token`）；启动引导与设置都读这一份。 */
  providers: ProviderView[];
  providersLoaded: boolean;
  providersError: string | null;
  /** 宿主发现到的技能（含禁用项）；设置里的「技能」页读这一份。 */
  skills: SkillView[];
  skillsLoading: boolean;
  skillsError: string | null;
  /** 定时任务：只在打开面板时拉（能力键缺失时入口都不显示）。 */
  schedules: ScheduleTask[];
  schedulesError: string | null;
  schedulesOpen: boolean;
  openSchedules: () => void;
  closeSchedules: () => void;
  loadSchedules: () => Promise<void>;
  createSchedule: (draft: ScheduleDraft) => Promise<boolean>;
  patchSchedule: (
    id: string,
    patch: Partial<ScheduleDraft> & { enabled?: boolean },
  ) => Promise<boolean>;
  removeSchedule: (id: string) => Promise<boolean>;
  currentSessionId: string | null;
  createError: string | null;
  projection: ProjectionState;
  baseline: Baseline | null;
  connection: ConnectionState;
  nowMs: number;
  /** 本地已裁决、durable `approval/response` 还没到的审批：不再显示接管条与等待态。 */
  decidedApprovals: Set<string>;
  following: boolean;
  unreadRows: number;
  scrollRequest: number;
  /** 自增即请求把最新一条用户消息顶到视口上缘；App 只认变化。 */
  anchorRequest: number;
  drafts: Record<string, { text: string; start: number; end: number }>;
  commands: CommandEntry[];
  commandsError: string | null;
  commandResults: { id: number; name: string; ok: boolean; output: string }[];
  nextCommandResultId: number;
  cancelling: boolean;
  /** 已结束会话正在请求续聊；按钮据此禁用，避免重复提交。 */
  resuming: boolean;
  resumeError: string | null;
  selectedToolCallId: string | null;
  interactionError: string | null;
  pending: PendingMessage[];
  nextPendingId: number;
  composerError: string | null;
  /** 已受理、等下一个轮边界生效的选择；`sinceSeq` 之后出现 `model/request` 即视为已生效。 */
  modelSwitch: {
    sessionId: string;
    selection: SwitchModelResponse["selection"];
    sinceSeq: number;
  } | null;
  modelError: string | null;
  /** 强度被降级时的那句说明（不是错误：宿主已按模型默认档生效）。 */
  modelNotice: string | null;
  /** 强度候选（`GET /models/efforts`）；旧宿主没有该端点时保持 null，菜单按内核词表兜底。 */
  effortCatalog: ModelEffortCatalog | null;
  loadEfforts: () => Promise<void>;
  /** 把选中的强度写回 provider 记录（重启后仍然保留）。 */
  saveProviderEffort: (providerId: string, effort: string) => Promise<void>;
  /** 设置对话框开合：侧栏与 composer 共用（菜单底部「进入模型设置」）。 */
  settingsOpen: boolean;
  setSettingsOpen: (open: boolean) => void;
  /** 已受理、等下一个轮边界生效的权限；`sinceSeq` 之后出现 `turn/start` 即视为已生效。 */
  permissionSwitch: {
    sessionId: string;
    permission: PermissionAxes;
    sinceSeq: number;
  } | null;
  permissionError: string | null;
  rightRailOpen: boolean;
  rightRailTab: RightRailTab;
  /** 主会话区页签：标题栏与画布共用（标题栏在画布外，切页不随滚动跑掉）。 */
  canvasTab: CanvasTab;
  replay: ReplayState;
  settings: Settings;
  activeArtifact: { path: string; title: string } | null;
  activeFile: { path: string; line: number | null } | null;
  diffSelection: string | null;
  workspaceState: WorkspaceState;
  workspacesLoaded: boolean;
  /** `lastSelectedWorkspaceId` 的内存镜像；null = 未选中（顶部「新会话」落「未分组」）。 */
  selectedWorkspaceId: string | null;
  /** 仅内存的「不可用原因」；「未分组」用 `"ungrouped"` 键。 */
  workspaceErrors: Record<string, string>;
  /** 自增即请求 composer 聚焦；组件只认变化，不判断「是否刚建会话」。 */
  focusComposerNonce: number;
  createWorkspace: (input: {
    path: string;
    title?: string;
    defaults?: Partial<WorkspaceDefaults> & { preset?: Preset };
  }) => string;
  updateWorkspace: (
    id: string,
    patch: { title?: string; defaults?: Partial<WorkspaceDefaults> },
  ) => void;
  removeWorkspace: (id: string) => void;
  selectWorkspace: (id: string | null) => void;
  createSessionInWorkspace: (workspaceId: string | null, draft?: string) => Promise<boolean>;
  bootstrap: () => Promise<void>;
  submitToken: (token: string) => Promise<void>;
  loadSessions: () => Promise<void>;
  watchSessions: () => () => void;
  loadProviders: () => Promise<void>;
  /** 重新扫描技能目录（宿主每次调用都重新扫盘）。 */
  loadSkills: () => Promise<void>;
  /** 切换一个技能的启用态：成功后只替换该行，不重拉整表。 */
  setSkillEnabled: (name: string, enabled: boolean) => Promise<boolean>;
  /** 导入技能包：成功后按宿主真源重拉列表；冲突与错误交给界面。 */
  importSkill: (input: SkillImportInput) => Promise<SkillImportResult>;
  saveProvider: (input: ProviderInput) => Promise<ProviderView | null>;
  removeProvider: (providerId: string) => Promise<boolean>;
  fetchProviderModels: (providerId: string) => Promise<ProviderModelsResponse | null>;
  useProvider: (providerId: string, model?: string) => Promise<ProviderView | null>;
  selectSession: (sessionId: string | null) => void;
  createSession: (body: CreateSessionBody) => Promise<boolean>;
  deleteSession: (sessionId: string) => Promise<boolean>;
  sendMessage: (content: string, attachmentIds?: readonly string[]) => Promise<SendResult>;
  /** 上传单个附件：成功给宿主侧 id，失败把原因交回 composer（不退回本地标记）。 */
  uploadAttachment: (
    sessionId: string,
    file: File,
    fallback?: File,
  ) => Promise<{ id: string } | { error: string }>;
  /** 首条消息之后让宿主总结标题；失败静默，保留派生标题。 */
  generateSessionTitle: (sessionId: string) => Promise<void>;
  setFollowing: (following: boolean) => void;
  requestScrollToBottom: () => void;
  setDraft: (sessionId: string, draft: { text: string; start: number; end: number }) => void;
  loadCommands: () => Promise<void>;
  runCommand: (text: string) => Promise<"done" | "queued" | "unknown" | "error" | "no-session">;
  cancelTurn: () => Promise<"cancelled" | "idle" | "error" | "no-session">;
  resumeSession: (sessionId: string) => Promise<"ok" | "busy" | "not-found" | "error" | "no-session">;
  switchModel: (body: Record<string, unknown>) => Promise<"ok" | "error" | "no-session">;
  switchPermission: (body: {
    sandbox: SandboxLevel;
    approval: ApprovalMode;
  }) => Promise<"ok" | "error" | "no-session">;
  exportEventLog: (sessionId: string) => Promise<readonly EventRecord[]>;
  selectTool: (callId: string | null) => void;
  startReplay: () => void;
  stopReplay: () => void;
  setReplaySpeed: (speed: ReplaySpeed) => void;
  updateSettings: (settings: Settings) => void;
  decideApproval: (toolCallId: string, decision: "approve" | "deny") => Promise<"ok" | "gone" | "error" | "no-session">;
  answerQuestion: (questionId: string, answer: string) => Promise<"ok" | "gone" | "error" | "no-session">;
  applyFrame: (frame: Frame) => void;
  applyFrames: (frames: readonly Frame[]) => void;
  toggleRightRail: () => void;
  openRightRail: (tab: RightRailTab) => void;
  setRightRailTab: (tab: RightRailTab) => void;
  setCanvasTab: (tab: CanvasTab) => void;
  setActiveArtifact: (artifact: { path: string; title: string } | null) => void;
  setActiveFile: (file: { path: string; line: number | null } | null) => void;
  setDiffSelection: (path: string | null) => void;
}

export const useAppStore = create<AppState>((set, get) => {
  const notifier = createNotifier({ onClick: (sessionId) => get().selectSession(sessionId) });

  /** 会话开流：活会话两段式（基线 → 回放）；已结束的顶层会话自动恢复，子代理子会话只读查看。 */
  function startStream(sessionId: string): void {
    stopStream();
    notifyBaselineSeq = null;
    attentionSeen = null;
    const controller = new AbortController();
    activeStream = controller;
    set({ connection: initialConnection });

    const onFrame = (frame: Frame) => {
      if (!controller.signal.aborted) enqueueFrame(controller, frame);
    };
    const onConnection = (connection: ConnectionState) => {
      if (controller.signal.aborted) return;
      // 终态前把队列里剩下的帧落下去，别让最后几条记录留在缓冲里。
      if (connection.status === "ended") runFrameFlush();
      set({ connection });
    };
    const onUnauthorized = () => {
      stopStream();
      clearToken();
      set({ phase: "no-token", tokenInvalid: true, baseline: null });
    };

    const entry = get().sessions.find((item) => item.session_id === sessionId);
    if ((entry?.depth ?? 0) > 0) {
      // 子代理子会话：只读查看（不按 status 分流），不自动 /resume。
      void (async () => {
        try {
          await replayHistory(sessionId, { signal: controller.signal, onFrame, onConnection });
        } catch (error) {
          if (controller.signal.aborted) return;
          if (error instanceof UnauthorizedError) onUnauthorized();
        }
      })();
      return;
    }
    if (entry?.status === "ended") {
      // 顶层已结束会话：打开即自动续聊；失败退回历史回放（不置回放终态）。
      void (async () => {
        const result = await get().resumeSession(sessionId);
        if (controller.signal.aborted || get().currentSessionId !== sessionId) return;
        if (result === "ok") return;
        try {
          await replayHistory(sessionId, {
            signal: controller.signal,
            onFrame,
            onConnection: () => {},
          });
        } catch (error) {
          if (controller.signal.aborted) return;
          if (error instanceof UnauthorizedError) onUnauthorized();
        }
      })();
      return;
    }

    stopClock?.();
    stopClock = startClock((nowMs) => {
      if (!controller.signal.aborted) set({ nowMs });
    });

    void (async () => {
      try {
        const snapshot = await loadSnapshot(sessionId, controller.signal);
        if (controller.signal.aborted) return;
        // 没有首帧 snapshot 只是没有基线，不阻塞第二段全量回放。
        if (snapshot !== null) {
          set({ baseline: { lastSeq: snapshot.last_seq, rows: snapshotRows(snapshot.messages) } });
          notifyBaselineSeq = snapshot.last_seq;
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof UnauthorizedError) {
          onUnauthorized();
          return;
        }
        // snapshot 失败不阻塞回放。
      }
      if (controller.signal.aborted) return;
      try {
        await connectLiveSession(sessionId, {
          signal: controller.signal,
          cursor: () => {
            const lastSeq = get().projection.lastSeq;
            return lastSeq >= 0 ? lastSeq : null;
          },
          onFrame,
          onConnection,
        });
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof UnauthorizedError) onUnauthorized();
      }
    })();
  }

  /** 只对连接基线之后、且会改变待决/轮尾的 durable 帧做差量并提醒。 */
  function maybeNotify(frame: Frame, beforeRecords: readonly EventRecord[]): void {
    if (frame.kind !== "durable" || !ATTENTION_FRAME_TYPES.has(frame.type)) return;
    const sessionId = get().currentSessionId;
    if (sessionId === null) return;
    if (attentionSeen === null) attentionSeen = attentionSnapshot(beforeRecords);
    const next = attentionSnapshot(get().projection.records);
    const baseline = notifyBaselineSeq;
    if (baseline !== null && frame.record.seq > baseline) {
      const entry = get().sessions.find((item) => item.session_id === sessionId);
      const events = attentionEvents(attentionSeen, next, {
        sessionId,
        title: entry?.title ?? "",
      });
      const { settings, replay } = get();
      if (
        settings.notifications.enabled &&
        notificationPermission() === "granted" &&
        !pageIsOnTop() &&
        !replay.active
      ) {
        for (const event of events) notifier.notify(event);
      }
    }
    attentionSeen = next;
  }


  function haltReplayTimer(): void {
    stopReplayTimer?.();
    stopReplayTimer = null;
  }

  function finishReplay(): void {
    haltReplayTimer();
    set((state) => ({ replay: { active: false, cursor: null, speed: state.replay.speed } }));
  }

  function nonChunkSeqs(): number[] {
    return get()
      .projection.records.filter((record) => record.type !== "assistant/chunk")
      .map((record) => record.seq);
  }

  function runReplay(seqs: number[], speed: ReplaySpeed): void {
    haltReplayTimer();
    stopReplayTimer = startReplayTicks({
      seqs,
      speed,
      onTick: (seq) => set((state) => ({ replay: { ...state.replay, cursor: seq } })),
      onDone: () => finishReplay(),
    });
  }

  /** 工作区状态与选中态只经这里落盘：存储访问只出现在 `runtime/prefs`。 */
  function commitWorkspaces(next: WorkspaceState): void {
    saveWorkspaces(next);
    set({
      workspaceState: next,
      selectedWorkspaceId: next.lastSelectedWorkspaceId ?? null,
    });
  }

  /** 新建成功的共用收尾：停旧流、进空态、刷新列表、把焦点交给 composer。 */
  function enterCreatedSession(sessionId: string): void {
    stopStream();
    haltReplayTimer();
    const rail = loadRightRail(sessionId);
    set((state) => ({
      currentSessionId: sessionId,
      projection: initialProjection,
      baseline: null,
      connection: initialConnection,
      pending: [],
      composerError: null,
      modelSwitch: null,
      modelError: null,
      modelNotice: null,
      permissionSwitch: null,
      permissionError: null,
      decidedApprovals: new Set<string>(),
      following: true,
      unreadRows: 0,
      commandResults: [],
      cancelling: false,
      resuming: false,
      resumeError: null,
      selectedToolCallId: null,
      interactionError: null,
      rightRailOpen: rail.open,
      rightRailTab: rail.tab,
      activeArtifact: null,
      activeFile: null,
      diffSelection: null,
      replay: initialReplay,
      focusComposerNonce: state.focusComposerNonce + 1,
    }));
  }

  const storedWorkspaces = loadWorkspaces();

  /**
   * 已结束会话的写路径续接：宿主回 `SESSION_NOT_FOUND` 时先 `resume`，成功后再重试一次。
   * 续接失败不改变输入可用性，只把 resume 的原因抛给调用方显示的横幅。
   */
  async function withContinuation<T>(sessionId: string, action: () => Promise<T>): Promise<T> {
    try {
      return await action();
    } catch (error) {
      if (!(error instanceof ApiError) || error.code !== "SESSION_NOT_FOUND") throw error;
      // 子代理子会话是只读视图：resume 也不会给它写入面。
      if ((get().sessions.find((item) => item.session_id === sessionId)?.depth ?? 0) > 0) {
        throw error;
      }
      const resumed = await get().resumeSession(sessionId);
      if (resumed !== "ok" && resumed !== "busy") {
        throw new Error(get().resumeError ?? "会话续接失败");
      }
      return action();
    }
  }

  return {
  phase: "checking",
  health: null,
  tokenInvalid: false,
  error: null,
  sessions: [],
  sessionsLoaded: false,
  sessionsError: null,
  providers: [],
  providersLoaded: false,
  providersError: null,
  skills: [],
  skillsLoading: false,
  skillsError: null,
  schedules: [],
  schedulesError: null,
  schedulesOpen: false,
  currentSessionId: null,
  createError: null,
  projection: initialProjection,
  baseline: null,
  connection: initialConnection,
  nowMs: Date.now(),
  decidedApprovals: new Set<string>(),
  following: true,
  unreadRows: 0,
  scrollRequest: 0,
  anchorRequest: 0,
  drafts: {},
  commands: [],
  commandsError: null,
  commandResults: [],
  nextCommandResultId: 1,
  cancelling: false,
  resuming: false,
  resumeError: null,
  selectedToolCallId: null,
  interactionError: null,
  pending: [],
  nextPendingId: 1,
  composerError: null,
  modelSwitch: null,
  modelError: null,
  modelNotice: null,
  effortCatalog: null,
  settingsOpen: false,
  permissionSwitch: null,
  permissionError: null,
  rightRailOpen: false,
  rightRailTab: "file",
  canvasTab: "conversation",
  activeArtifact: null,
  activeFile: null,
  diffSelection: null,
  replay: initialReplay,
  settings: loadSettings(),
  workspaceState: storedWorkspaces,
  workspacesLoaded: true,
  selectedWorkspaceId: storedWorkspaces.lastSelectedWorkspaceId ?? null,
  workspaceErrors: {},
  focusComposerNonce: 0,

  async bootstrap() {
    const token = readToken();
    if (token === null || token === "") {
      set({ phase: "no-token", health: null, error: null });
      return;
    }
    set({ phase: "checking", error: null });
    try {
      const health = await requestHealth();
      if (health.protocol !== 1) {
        set({ phase: "incompatible", health, tokenInvalid: false });
        return;
      }
      set({ phase: "ready", health, tokenInvalid: false });
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", health: null, tokenInvalid: true });
        return;
      }
      set({ phase: "error", health: null, error: "无法连接控制面" });
    }
  },

  async submitToken(token) {
    const trimmed = token.trim();
    if (trimmed === "") return;
    writeToken(trimmed);
    set({ tokenInvalid: false });
    await get().bootstrap();
  },

  async loadSessions() {
    const requestId = (sessionsRequest += 1);
    try {
      const sessions = await listSessions();
      // 旧响应晚到会把手上的 ended/idle 覆盖回去，直接丢弃。
      if (requestId !== sessionsRequest) return;
      set({ sessions, sessionsLoaded: true, sessionsError: null });
    } catch (error) {
      if (requestId !== sessionsRequest) return;
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true, sessions: [], currentSessionId: null });
        return;
      }
      // 刷新失败不清空已渲染列表，只在顶部提示。
      set({ sessionsLoaded: true, sessionsError: messageOf(error) });
    }
  },

  watchSessions() {
    return watchSessionPolling(() => void get().loadSessions());
  },

  async loadProviders() {
    try {
      const listed = await listProviders();
      set({
        providers: Array.isArray(listed.providers) ? listed.providers : [],
        providersLoaded: true,
        providersError: null,
      });
      // 换浏览器 / 清缓存后 localStorage 里没有默认 provider：宿主有默认记录就吸收它，
      // 否则新建会话不带 provider_id，会落到宿主的 mock 默认并返回技术性 400。
      const settings = get().settings;
      if (
        settings.default_provider_id === undefined &&
        !isProviderConfigured(settings.profiles) &&
        listed.default_provider_id !== null
      ) {
        get().updateSettings({ ...settings, default_provider_id: listed.default_provider_id });
      }
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return;
      }
      set({ providersLoaded: true, providersError: messageOf(error) });
    }
  },

  async loadSkills() {
    set({ skillsLoading: true, skillsError: null });
    try {
      const listed = await listSkills();
      set({
        skills: Array.isArray(listed.skills) ? listed.skills : [],
        skillsLoading: false,
        skillsError: null,
      });
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return;
      }
      set({ skillsLoading: false, skillsError: messageOf(error) });
    }
  },

  async setSkillEnabled(name, enabled) {
    try {
      const response = await patchSkill(name, enabled);
      set({
        skills: get().skills.map((skill) =>
          skill.name === name ? response.skill : skill,
        ),
        skillsError: null,
      });
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      // 开关失败保留原状态：只有错误文本变，行不改。
      set({ skillsError: messageOf(error) });
      return false;
    }
  },

  openSchedules() {
    // 拉取由面板挂载时的 effect 负责：打开一次只发一次 GET，不在入口预取。
    set({ schedulesOpen: true });
  },

  closeSchedules() {
    set({ schedulesOpen: false });
  },

  async loadSchedules() {
    try {
      const schedules = await listSchedules();
      set({ schedules, schedulesError: null });
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return;
      }
      // 刷新失败不清空已渲染列表，只在面板顶部提示（与 /sessions 同一口径）。
      set({ schedulesError: messageOf(error) });
    }
  },

  async createSchedule(draft) {
    try {
      const created = await createScheduleRequest(draft);
      set({ schedules: [...get().schedules, created], schedulesError: null });
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      set({ schedulesError: messageOf(error) });
      return false;
    }
  },

  async patchSchedule(id, patch) {
    try {
      const updated = await patchScheduleRequest(id, patch);
      // 只替换这一行：不重拉整表，切走再切回也只有一个在途请求的语义由调用方保证。
      set({
        schedules: get().schedules.map((task) => (task.id === id ? updated : task)),
        schedulesError: null,
      });
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      set({ schedulesError: messageOf(error) });
      return false;
    }
  },

  async removeSchedule(id) {
    try {
      await deleteScheduleRequest(id);
      set({
        schedules: get().schedules.filter((task) => task.id !== id),
        schedulesError: null,
      });
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      set({ schedulesError: messageOf(error) });
      return false;
    }
  },

  async importSkill(input) {
    try {
      const response = await importSkillRequest(input);
      // 以宿主发现结果为真源：本地追加会造出同名重复行（跨层导入的旧缺口）。
      await get().loadSkills();
      return { status: "ok", skill: response.skill };
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return { status: "error", message: "访问令牌已失效，请重新输入。" };
      }
      if (error instanceof ApiError && error.code === "SKILL_EXISTS") {
        return { status: "conflict", message: error.detail };
      }
      return { status: "error", message: skillImportMessage(error) };
    }
  },

  async saveProvider(input) {
    set({ providersError: null });
    try {
      const saved = await saveProviderCompat(input);
      await get().loadProviders();
      // 视觉勾选随 provider 走：宿主认这个字段就落宿主；旧宿主拒收时仍记在壳侧设置里。
      if (input.vision !== undefined) {
        const settings = get().settings;
        get().updateSettings({
          ...settings,
          providerVision: { ...(settings.providerVision ?? {}), [saved.provider.id]: input.vision },
        });
      }
      // 第一条 provider 自动成为默认：把 id 记进设置，新建会话就引用它。
      const settings = get().settings;
      if (settings.default_provider_id === undefined && saved.default_provider_id !== null) {
        get().updateSettings({ ...settings, default_provider_id: saved.default_provider_id });
      }
      return saved.provider;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return null;
      }
      set({ providersError: messageOf(error) });
      return null;
    }
  },

  async removeProvider(providerId) {
    try {
      await removeProviderRequest(providerId);
      const settings = get().settings;
      if (settings.default_provider_id === providerId) {
        const next: Settings = { ...settings };
        delete next.default_provider_id;
        get().updateSettings(next);
      }
      await get().loadProviders();
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      set({ providersError: messageOf(error) });
      return false;
    }
  },

  async fetchProviderModels(providerId) {
    try {
      const listed = await requestProviderModels(providerId);
      await get().loadProviders();
      return listed;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return null;
      }
      set({ providersError: messageOf(error) });
      return null;
    }
  },

  async useProvider(providerId, model) {
    try {
      const saved = await setProviderDefault(providerId, model);
      get().updateSettings({ ...get().settings, default_provider_id: providerId });
      await get().loadProviders();
      return saved.provider;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return null;
      }
      set({ providersError: messageOf(error) });
      return null;
    }
  },

  selectSession(sessionId) {
    if (sessionId === get().currentSessionId) return;
    stopStream();
    haltReplayTimer();
    const rail = sessionId === null ? { open: false, tab: "file" as const } : loadRightRail(sessionId);
    set({
      currentSessionId: sessionId,
      projection: initialProjection,
      baseline: null,
      connection: initialConnection,
      pending: [],
      composerError: null,
      modelSwitch: null,
      modelError: null,
      modelNotice: null,
      permissionSwitch: null,
      permissionError: null,
      decidedApprovals: new Set<string>(),
      following: true,
      unreadRows: 0,
      commandResults: [],
      cancelling: false,
      resuming: false,
      resumeError: null,
      selectedToolCallId: null,
      interactionError: null,
      rightRailOpen: rail.open,
      rightRailTab: rail.tab,
      activeArtifact: null,
      activeFile: null,
      diffSelection: null,
      replay: initialReplay,
    });
    if (sessionId !== null) {
      startStream(sessionId);
      void get().loadCommands();
    }
  },

  async createSession(body) {
    set({ createError: null });
    try {
      const created = await requestCreateSession(body);
      shellCreatedSessions.add(created.session_id);
      enterCreatedSession(created.session_id);
      await get().loadSessions();
      void get().loadCommands();
      startStream(created.session_id);
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      set({ createError: messageOf(error) });
      return false;
    }
  },

  createWorkspace(input) {
    const now = new Date().toISOString();
    const next = upsertWorkspace(get().workspaceState, {
      id: crypto.randomUUID(),
      path: input.path,
      title: input.title ?? "",
      defaults: { preset: "standard", ...input.defaults },
      createdAt: now,
    });
    commitWorkspaces(next);
    const path = normalizePath(input.path);
    const created = next.workspaces.find((item) => item.path === path);
    return created?.id ?? "";
  },

  updateWorkspace(id, patch) {
    const existing = get().workspaceState.workspaces.find((item) => item.id === id);
    if (existing === undefined) return;
    const updated: Workspace = {
      ...existing,
      title: patch.title ?? existing.title,
      defaults: { ...existing.defaults, ...patch.defaults },
    };
    commitWorkspaces(upsertWorkspace(get().workspaceState, updated));
  },

  removeWorkspace(id) {
    commitWorkspaces(removeWorkspaceFromState(get().workspaceState, id));
  },

  selectWorkspace(id) {
    commitWorkspaces({ ...get().workspaceState, lastSelectedWorkspaceId: id ?? undefined });
  },

  async createSessionInWorkspace(workspaceId, draft) {
    const key = workspaceId ?? "ungrouped";
    set((state) => {
      const errors = { ...state.workspaceErrors };
      delete errors[key];
      return { workspaceErrors: errors, createError: null };
    });
    const workspace =
      workspaceId === null
        ? null
        : get().workspaceState.workspaces.find((item) => item.id === workspaceId) ?? null;
    const plan = planSessionBody(workspace, get().settings, get().health?.capabilities ?? null);
    // 请求体里没有任何 provider：宿主的默认 provider 是 mock，缺 fixture 时会回
    // `--provider mock 需要 --fixture` 这类技术错误。失败原因换成可读的引导，
    // 但请求照发——宿主也可能用启动参数配好了默认 provider。
    const planHasProvider =
      plan.body.provider_id !== undefined || plan.body.provider !== undefined;
    try {
      const created = await requestCreateSession(plan.body);
      shellCreatedSessions.add(created.session_id);
      // 门户带进来的首条消息先落成新会话的草稿：dock 里的输入卡挂载后能接着改，
      // 发送失败也不丢人刚打的字（成功路径由 Composer 自己清草稿）。
      if (draft !== undefined) {
        set((state) => ({
          drafts: {
            ...state.drafts,
            [created.session_id]: { text: draft, start: draft.length, end: draft.length },
          },
        }));
      }
      enterCreatedSession(created.session_id);
      await get().loadSessions();
      void get().loadCommands();
      startStream(created.session_id);
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      const classified = classifyCreateError(messageOf(error));
      const raw = messageOf(error);
      // 请求体里没有任何 provider 且宿主回的是 mock 缺 fixture：这是「还没配模型服务」，
      // 不该把 `--provider mock 需要 --fixture` 原样抛给用户，换成能行动的引导。
      const human =
        !planHasProvider && /--provider mock 需要 --fixture/.test(raw)
          ? "还没有配置模型服务：先点「配置模型服务」添加一个模型服务"
          : classified.human;
      if (classified.code === "INVALID_ARGUMENT") {
        if (workspaceId === null) {
          set({ createError: human });
        } else {
          set((state) => ({
            workspaceErrors: { ...state.workspaceErrors, [key]: human },
          }));
        }
      } else {
        set({ createError: human });
      }
      return false;
    }
  },

  async deleteSession(sessionId) {
    try {
      await requestDeleteSession(sessionId);
      if (get().currentSessionId === sessionId) {
        stopStream();
        haltReplayTimer();
      }
      set((state) => ({
        currentSessionId:
          state.currentSessionId === sessionId ? null : state.currentSessionId,
        projection: state.currentSessionId === sessionId ? initialProjection : state.projection,
        baseline: state.currentSessionId === sessionId ? null : state.baseline,
        connection: state.currentSessionId === sessionId ? initialConnection : state.connection,
        pending: state.currentSessionId === sessionId ? [] : state.pending,
        decidedApprovals:
          state.currentSessionId === sessionId
            ? new Set<string>()
            : state.decidedApprovals,
        rightRailOpen: state.currentSessionId === sessionId ? false : state.rightRailOpen,
        rightRailTab: state.currentSessionId === sessionId ? "file" : state.rightRailTab,
        activeArtifact: state.currentSessionId === sessionId ? null : state.activeArtifact,
        activeFile: state.currentSessionId === sessionId ? null : state.activeFile,
        diffSelection: state.currentSessionId === sessionId ? null : state.diffSelection,
        replay: state.currentSessionId === sessionId ? initialReplay : state.replay,
      }));
      await get().loadSessions();
      return true;
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return false;
      }
      set({ sessionsError: messageOf(error) });
      return false;
    }
  },

  async sendMessage(content, attachmentIds) {
    const trimmed = content.trim();
    const ids = attachmentIds ?? [];
    const sessionId = get().currentSessionId;
    // 纯附件消息合法：content 空但有附件 id 就照发。
    if (sessionId === null || (trimmed === "" && ids.length === 0)) return "no-session";
    set({ composerError: null });
    // 首条消息之后让宿主另发一次模型请求总结标题；已有轮次的会话不再打扰模型。
    const known = get().sessions.find((entry) => entry.session_id === sessionId);
    // 已结束的顶层会话：发送前先续接。失败只留恢复横幅，消息不落，草稿仍在输入框。
    if (known?.status === "ended" && (known.depth ?? 0) === 0) {
      const resumed = await get().resumeSession(sessionId);
      if (resumed !== "ok" && resumed !== "busy") return "error";
    }
    const baselineSeq = get().projection.lastSeq;
    const firstMessage = known === undefined || known.turns === 0;
    try {
      const accepted = await withContinuation(sessionId, () =>
        requestSendMessage(sessionId, trimmed, ids),
      );
      set((state) => {
        // 纯附件消息没有正文：不造空气泡，只把视口推到最新。
        if (trimmed === "") {
          return { anchorRequest: state.anchorRequest + 1 };
        }
        // 快速一轮可能在 POST 返回前就已落盘 durable user/message；append 后立刻收口一次，
        // 否则乐观气泡会一直留到下一次事件或刷新。
        const pending = reconcilePending(
          [
            ...state.pending,
            {
              id: state.nextPendingId,
              content: trimmed,
              queued: accepted.queued,
              baselineSeq,
            },
          ],
          state.projection.records,
        );
        return {
          pending,
          nextPendingId: state.nextPendingId + 1,
          anchorRequest: state.anchorRequest + 1,
        };
      });
      void get().loadSessions();
      // 首条消息之后让宿主另发一次模型请求总结标题；只替壳自己新建的会话发，
      // 历史会话（已有标题）与外部建的会话不在这里添模型调用。
      if (firstMessage && shellCreatedSessions.has(sessionId)) {
        void get().generateSessionTitle(sessionId);
      }
      return accepted.queued ? "queued" : "sent";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      if (error instanceof ApiError && error.code === "SESSION_BUSY") {
        set({ composerError: "上一条还在跑" });
        return "busy";
      }
      set({ composerError: messageOf(error) });
      return "error";
    }
  },

  async uploadAttachment(sessionId, file, fallback) {
    try {
      const id = await withContinuation(sessionId, () =>
        requestUploadAttachment(sessionId, file, fallback),
      );
      return { id };
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return { error: "访问令牌失效，请重新输入" };
      }
      return { error: messageOf(error) };
    }
  },

  async generateSessionTitle(sessionId) {
    try {
      const result = await requestGenerateTitle(sessionId);
      if (!result.generated) return;
      set((state) => ({
        sessions: state.sessions.map((entry) =>
          entry.session_id === sessionId ? { ...entry, title: result.title } : entry,
        ),
      }));
      void get().loadSessions();
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
      }
      // 标题失败沿用派生标题：不把技术错误抛给会话主区。
    }
  },

  async switchModel(body) {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return "no-session";
    set({ modelError: null, modelNotice: null });
    try {
      const accepted = await withContinuation(sessionId, () => requestSwitchModel(sessionId, body));
      // 旧宿主不返回 degraded：按「没有降级」处理，不拿 undefined 当对象读。
      const degraded = accepted.degraded ?? null;
      set({
        modelSwitch: {
          sessionId,
          selection: accepted.selection,
          sinceSeq: accepted.cursor,
        },
        modelNotice:
          degraded === null
            ? null
            : `${degraded.requested} 不被这个模型支持，已按 ${degraded.applied ?? "默认档"} 生效`,
      });
      return "ok";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      set({ modelError: messageOf(error) });
      return "error";
    }
  },

  async loadEfforts() {
    try {
      set({ effortCatalog: await listModelEfforts() });
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return;
      }
      // 旧宿主没有这个端点：菜单按内核同一份词表兜底，不把设置面卡死。
      set({ effortCatalog: null });
    }
  },

  async saveProviderEffort(providerId, effort) {
    const record = get().providers.find((item) => item.id === providerId);
    if (record === undefined) return;
    await get().saveProvider({
      id: record.id,
      mode: record.mode,
      preset: record.preset,
      base_url: record.base_url,
      model: record.model,
      proxy: record.proxy,
      vision: record.vision ?? false,
      reasoning_effort: effort,
    });
  },

  setSettingsOpen(open) {
    set({ settingsOpen: open });
  },

  async switchPermission(body) {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return "no-session";
    set({ permissionError: null });
    try {
      const accepted = await withContinuation(sessionId, () =>
        requestSwitchPermission(sessionId, body),
      );
      set({
        permissionSwitch: {
          sessionId,
          permission: accepted.permission,
          sinceSeq: accepted.cursor,
        },
      });
      return "ok";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      set({ permissionError: messageOf(error) });
      return "error";
    }
  },

  setFollowing(following) {
    set({ following, unreadRows: following ? 0 : get().unreadRows });
  },

  requestScrollToBottom() {
    set({ following: true, unreadRows: 0, scrollRequest: get().scrollRequest + 1 });
  },

  setDraft(sessionId, draft) {
    set((state) => ({ drafts: { ...state.drafts, [sessionId]: draft } }));
  },

  async loadCommands() {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return;
    try {
      const body = await listCommands(sessionId);
      set({ commands: body.commands, commandsError: null });
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return;
      }
      set({ commandsError: "命令目录不可用" });
    }
  },

  async exportEventLog(sessionId) {
    const controller = new AbortController();
    return fetchHistoryRecords(sessionId, controller.signal);
  },

  async runCommand(text) {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return "no-session";
    const match = /^\/(\S+)\s*([\s\S]*)$/.exec(text.trim());
    if (match === null) return "unknown";
    const name = match[1];
    const args = match[2].trim();
    const known = get().commands.some((command) => command.name === name);
    if (!known) {
      set({ composerError: `未知命令：/${name}` });
      return "unknown";
    }
    set({ composerError: null });
    try {
      const accepted = await withContinuation(sessionId, () =>
        requestCommand(sessionId, name, args),
      );
      if (accepted.queued === true) return "queued";
      set((state) => ({
        commandResults: [
          ...state.commandResults,
          {
            id: state.nextCommandResultId,
            name,
            ok: accepted.ok !== false,
            output: accepted.output ?? "",
          },
        ],
        nextCommandResultId: state.nextCommandResultId + 1,
      }));
      return "done";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      set({ composerError: messageOf(error) });
      return "error";
    }
  },

  async cancelTurn() {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return "no-session";
    try {
      const result = await requestCancel(sessionId);
      set({ cancelling: result.cancelled });
      return result.cancelled ? "cancelled" : "idle";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      set({ composerError: messageOf(error) });
      return "error";
    }
  },

  async resumeSession(sessionId) {
    if (get().currentSessionId !== sessionId) return "no-session";
    if ((get().sessions.find((item) => item.session_id === sessionId)?.depth ?? 0) > 0) {
      return "no-session";
    }
    // 统计里的「在途」按会话记：同一会话切走再切回也复用同一任务，绝不发第二个 POST。
    const existing = resumeTasks.get(sessionId);
    if (existing !== undefined) {
      set({ resuming: true });
      return existing;
    }
    set({ resuming: true });
    const task = (async (): Promise<ResumeResult> => {
      try {
        const resumed = await requestResume(sessionId);
        set((state) => ({
          sessions: state.sessions.map((session) =>
            session.session_id === sessionId ? resumed : session,
          ),
          ...(state.currentSessionId === sessionId ? { resuming: false, resumeError: null } : {}),
        }));
        // 等待期间用户可能已经切走：绝不把旧会话的流重新接到新画布上，也不覆盖新会话状态。
        if (get().currentSessionId !== sessionId) return "no-session";
        // 条目已转 idle，startStream 会走「活会话两段式」，与打开 idle 会话完全同路径。
        startStream(sessionId);
        return "ok";
      } catch (error) {
        if (error instanceof UnauthorizedError) {
          stopStream();
          clearToken();
          set((state) => ({
            phase: "no-token",
            tokenInvalid: true,
            baseline: null,
            ...(state.currentSessionId === sessionId ? { resuming: false } : {}),
          }));
          return "error";
        }
        if (get().currentSessionId !== sessionId) return "no-session";
        const code = error instanceof ApiError ? error.code : "";
        if (code === "SESSION_BUSY") {
          set({ resuming: false, resumeError: "会话仍在运行，无法恢复" });
          return "busy";
        }
        if (code === "SESSION_NOT_FOUND") {
          set({ resuming: false, resumeError: "宿主里找不到这个会话" });
          return "not-found";
        }
        set({ resuming: false, resumeError: messageOf(error) });
        return "error";
      } finally {
        resumeTasks.delete(sessionId);
      }
    })();
    resumeTasks.set(sessionId, task);
    return task;
  },

  selectTool(callId) {
    if (callId === null) {
      set({ selectedToolCallId: null });
      return;
    }
    set({ selectedToolCallId: callId, rightRailOpen: true, rightRailTab: "tool" });
    const sessionId = get().currentSessionId;
    if (sessionId !== null) saveRightRail(sessionId, { open: true, tab: "tool" });
  },

  startReplay() {
    const seqs = nonChunkSeqs();
    if (seqs.length === 0) return;
    const speed = get().replay.speed;
    set({ replay: { active: true, cursor: -1, speed } });
    runReplay(seqs, speed);
  },

  stopReplay() {
    if (get().replay.active) finishReplay();
    else haltReplayTimer();
  },

  setReplaySpeed(speed) {
    const current = get().replay;
    set({ replay: { ...current, speed } });
    if (!current.active) return;
    const remaining = nonChunkSeqs().filter((seq) => seq > (current.cursor ?? -1));
    if (remaining.length === 0) {
      finishReplay();
      return;
    }
    runReplay(remaining, speed);
  },

  updateSettings(settings) {
    saveSettings(settings);
    set({ settings });
  },

  async decideApproval(toolCallId, decision) {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return "no-session";
    set({ interactionError: null });
    try {
      await requestApproval(sessionId, toolCallId, decision);
      set((state) => {
        const next = new Set(state.decidedApprovals);
        next.add(toolCallId);
        return { decidedApprovals: next };
      });
      return "ok";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      if (error instanceof ApiError && error.status === 404) {
        set((state) => {
          const next = new Set(state.decidedApprovals);
          next.add(toolCallId);
          return { decidedApprovals: next };
        });
        return "gone";
      }
      set({ interactionError: messageOf(error) });
      return "error";
    }
  },

  async answerQuestion(questionId, answer) {
    const sessionId = get().currentSessionId;
    if (sessionId === null) return "no-session";
    if (answer.trim() === "") return "error";
    set({ interactionError: null });
    try {
      await requestAnswer(sessionId, questionId, answer.trim());
      return "ok";
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true });
        return "error";
      }
      if (error instanceof ApiError && error.status === 404) return "gone";
      set({ interactionError: messageOf(error) });
      return "error";
    }
  },

  applyFrame(frame) {
    get().applyFrames([frame]);
  },

  applyFrames(frames) {
    if (frames.length === 0) return;
    const before = get().projection;
    const projection = reduceMany(before, frames);
    if (projection === before) return;
    const closed = frames.some((frame) => frame.type === "turn/end");
    set({
      projection,
      pending: reconcilePending(get().pending, projection.records),
      unreadRows: get().following ? 0 : get().unreadRows + 1,
      cancelling: closed ? false : get().cancelling,
      // 「上一条还在跑」是上一轮的瞬时结论：轮一收尾就作废，不能留成常驻错误。
      composerError: closed ? null : get().composerError,
    });
    for (const frame of frames) maybeNotify(frame, before.records);
  },

  toggleRightRail() {
    const open = !get().rightRailOpen;
    set({ rightRailOpen: open });
    const sessionId = get().currentSessionId;
    if (sessionId !== null) saveRightRail(sessionId, { open, tab: get().rightRailTab });
  },

  openRightRail(tab) {
    set({ rightRailOpen: true, rightRailTab: tab });
    const sessionId = get().currentSessionId;
    if (sessionId !== null) saveRightRail(sessionId, { open: true, tab });
  },

  setRightRailTab(tab) {
    set({ rightRailTab: tab });
    const sessionId = get().currentSessionId;
    if (sessionId !== null) saveRightRail(sessionId, { open: get().rightRailOpen, tab });
  },

  setCanvasTab(tab) {
    set({ canvasTab: tab });
  },

  setActiveArtifact(artifact) {
    set({ activeArtifact: artifact });
  },

  setActiveFile(file) {
    set({ activeFile: file });
  },

  setDiffSelection(path) {
    set({ diffSelection: path });
  },
  };
});
