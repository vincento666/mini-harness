import { create } from "zustand";
import {
  initialConnection,
  type ConnectionState,
} from "../core/connection";
import type { Frame } from "../core/events";
import { reconcilePending, type PendingMessage } from "../core/pending";
import { initialProjection, reduce, type ProjectionState } from "../core/reduce";
import { snapshotRows, type Baseline } from "../core/transcript";
import {
  connectLiveSession,
  listSessions,
  loadSnapshot,
  replayHistory,
  requestCreateSession,
  requestDeleteSession,
  requestSendMessage,
  watchSessions as watchSessionPolling,
} from "../runtime/controller";
import {
  ApiError,
  clearToken,
  readToken,
  requestHealth,
  UnauthorizedError,
  writeToken,
} from "../runtime/http";
import type { CreateSessionBody, Health, SessionEntry } from "../runtime/types";

export type AppPhase = "checking" | "no-token" | "ready" | "incompatible" | "error";

export type SendResult = "sent" | "queued" | "busy" | "error" | "no-session";

function messageOf(error: unknown): string {
  if (error instanceof ApiError) return `${error.code}: ${error.detail}`;
  return "请求失败";
}

/** 同一时刻只有一条会话连接；换会话或关闭时先中断旧连接。 */
let activeStream: AbortController | null = null;

function stopStream(): void {
  activeStream?.abort();
  activeStream = null;
}

interface AppState {
  phase: AppPhase;
  health: Health | null;
  tokenInvalid: boolean;
  error: string | null;
  sessions: SessionEntry[];
  sessionsError: string | null;
  currentSessionId: string | null;
  createError: string | null;
  projection: ProjectionState;
  baseline: Baseline | null;
  connection: ConnectionState;
  pending: PendingMessage[];
  nextPendingId: number;
  composerError: string | null;
  bootstrap: () => Promise<void>;
  submitToken: (token: string) => Promise<void>;
  loadSessions: () => Promise<void>;
  watchSessions: () => () => void;
  selectSession: (sessionId: string | null) => void;
  createSession: (body: CreateSessionBody) => Promise<boolean>;
  deleteSession: (sessionId: string) => Promise<boolean>;
  sendMessage: (content: string) => Promise<SendResult>;
  applyFrame: (frame: Frame) => void;
}

export const useAppStore = create<AppState>((set, get) => {
  /** 会话开流：活会话两段式（基线 → 回放），已结束会话只读回放。 */
  function startStream(sessionId: string): void {
    stopStream();
    const controller = new AbortController();
    activeStream = controller;
    set({ connection: initialConnection });

    const onFrame = (frame: Frame) => {
      if (!controller.signal.aborted) get().applyFrame(frame);
    };
    const onConnection = (connection: ConnectionState) => {
      if (!controller.signal.aborted) set({ connection });
    };
    const onUnauthorized = () => {
      stopStream();
      clearToken();
      set({ phase: "no-token", tokenInvalid: true, baseline: null });
    };

    if (get().sessions.find((item) => item.session_id === sessionId)?.status === "ended") {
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

    void (async () => {
      try {
        const snapshot = await loadSnapshot(sessionId, controller.signal);
        if (controller.signal.aborted || snapshot === null) return;
        set({ baseline: { lastSeq: snapshot.last_seq, rows: snapshotRows(snapshot.messages) } });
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

  return {
  phase: "checking",
  health: null,
  tokenInvalid: false,
  error: null,
  sessions: [],
  sessionsError: null,
  currentSessionId: null,
  createError: null,
  projection: initialProjection,
  baseline: null,
  connection: initialConnection,
  pending: [],
  nextPendingId: 1,
  composerError: null,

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
    try {
      const sessions = await listSessions();
      set({ sessions, sessionsError: null });
    } catch (error) {
      if (error instanceof UnauthorizedError) {
        clearToken();
        set({ phase: "no-token", tokenInvalid: true, sessions: [], currentSessionId: null });
        return;
      }
      // 刷新失败不清空已渲染列表，只在顶部提示。
      set({ sessionsError: messageOf(error) });
    }
  },

  watchSessions() {
    return watchSessionPolling(() => void get().loadSessions());
  },

  selectSession(sessionId) {
    if (sessionId === get().currentSessionId) return;
    stopStream();
    set({
      currentSessionId: sessionId,
      projection: initialProjection,
      baseline: null,
      connection: initialConnection,
      pending: [],
      composerError: null,
    });
    if (sessionId !== null) startStream(sessionId);
  },

  async createSession(body) {
    set({ createError: null });
    try {
      const created = await requestCreateSession(body);
      stopStream();
      set({
        currentSessionId: created.session_id,
        projection: initialProjection,
        baseline: null,
        connection: initialConnection,
        pending: [],
        composerError: null,
      });
      await get().loadSessions();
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

  async deleteSession(sessionId) {
    try {
      await requestDeleteSession(sessionId);
      if (get().currentSessionId === sessionId) stopStream();
      set((state) => ({
        currentSessionId:
          state.currentSessionId === sessionId ? null : state.currentSessionId,
        projection: state.currentSessionId === sessionId ? initialProjection : state.projection,
        baseline: state.currentSessionId === sessionId ? null : state.baseline,
        connection: state.currentSessionId === sessionId ? initialConnection : state.connection,
        pending: state.currentSessionId === sessionId ? [] : state.pending,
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

  async sendMessage(content) {
    const trimmed = content.trim();
    const sessionId = get().currentSessionId;
    if (trimmed === "" || sessionId === null) return "no-session";
    set({ composerError: null });
    const baselineSeq = get().projection.lastSeq;
    try {
      const accepted = await requestSendMessage(sessionId, trimmed);
      set((state) => ({
        pending: [
          ...state.pending,
          {
            id: state.nextPendingId,
            content: trimmed,
            queued: accepted.queued,
            baselineSeq,
          },
        ],
        nextPendingId: state.nextPendingId + 1,
      }));
      void get().loadSessions();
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

  applyFrame(frame) {
    const projection = reduce(get().projection, frame);
    if (projection === get().projection) return;
    set({
      projection,
      pending: reconcilePending(get().pending, projection.records),
    });
  },
  };
});
