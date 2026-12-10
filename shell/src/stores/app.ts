import { create } from "zustand";
import {
  listSessions,
  requestCreateSession,
  requestDeleteSession,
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

function messageOf(error: unknown): string {
  if (error instanceof ApiError) return `${error.code}: ${error.detail}`;
  return "请求失败";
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
  bootstrap: () => Promise<void>;
  submitToken: (token: string) => Promise<void>;
  loadSessions: () => Promise<void>;
  watchSessions: () => () => void;
  selectSession: (sessionId: string | null) => void;
  createSession: (body: CreateSessionBody) => Promise<boolean>;
  deleteSession: (sessionId: string) => Promise<boolean>;
}

export const useAppStore = create<AppState>((set, get) => ({
  phase: "checking",
  health: null,
  tokenInvalid: false,
  error: null,
  sessions: [],
  sessionsError: null,
  currentSessionId: null,
  createError: null,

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
    set({ currentSessionId: sessionId });
  },

  async createSession(body) {
    set({ createError: null });
    try {
      const created = await requestCreateSession(body);
      set({ currentSessionId: created.session_id });
      await get().loadSessions();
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
      set((state) => ({
        currentSessionId:
          state.currentSessionId === sessionId ? null : state.currentSessionId,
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
}));
