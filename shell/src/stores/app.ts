import { create } from "zustand";
import {
  clearToken,
  readToken,
  requestHealth,
  UnauthorizedError,
  writeToken,
} from "../runtime/http";
import type { Health } from "../runtime/types";

export type AppPhase = "checking" | "no-token" | "ready" | "incompatible" | "error";

interface AppState {
  phase: AppPhase;
  health: Health | null;
  tokenInvalid: boolean;
  error: string | null;
  bootstrap: () => Promise<void>;
  submitToken: (token: string) => Promise<void>;
}

export const useAppStore = create<AppState>((set, get) => ({
  phase: "checking",
  health: null,
  tokenInvalid: false,
  error: null,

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
}));
