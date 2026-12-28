import { create } from "zustand";
import { ApiError } from "../runtime/http";
import { connectScheduleStream, fetchScheduleState, type ScheduleChanged, type ScheduleItem, type ScheduleProject, type ScheduleScope, type ScheduleStage, type ScheduleView } from "../runtime/schedule";

interface ScheduleStore {
  open: boolean; assistantSessionId: string | null; epoch: string | null; revision: number; workspace: Record<string, unknown> | null;
  today: string; rangeStart: string; rangeEnd: string; projects: ScheduleProject[]; items: ScheduleItem[]; stages: ScheduleStage[];
  activeTimer: Record<string, unknown> | null; pendingProposals: Record<string, unknown>[]; selectedId: string | null;
  view: ScheduleView; calMode: string; scope: ScheduleScope; error: string | null;
  connect: () => Promise<void>; disconnect: () => void; loadState: () => Promise<void>; openAssistant: () => void; closeAssistant: () => void;
  setView: (view: ScheduleView) => void; setScope: (scope: ScheduleScope) => void; selectItem: (id: string | null) => void; applyChanged: (event: ScheduleChanged) => void; setError: (error: string | null) => void;
}

const messageOf = (error: unknown): string => error instanceof ApiError ? `${error.code}: ${error.detail}` : "请求失败";
let stream: AbortController | null = null;
let started = false;

export const useScheduleStore = create<ScheduleStore>((set, get) => ({
  open: false, assistantSessionId: null, epoch: null, revision: 0, workspace: null,
  today: "", rangeStart: "", rangeEnd: "", projects: [], items: [], stages: [],
  activeTimer: null, pendingProposals: [], selectedId: null,
  view: "matrix", calMode: "month", scope: "mine", error: null,

  async loadState() {
    try {
      const snapshot = await fetchScheduleState();
      const { state } = snapshot;
      set({ epoch: snapshot.epoch, revision: snapshot.revision, workspace: state.workspace ?? null, today: state.today ?? "", rangeStart: state.rangeStart ?? state.today ?? "", rangeEnd: state.rangeEnd ?? "", projects: state.projects ?? [], items: state.items ?? [], stages: state.stages ?? [], activeTimer: state.activeTimer ?? null, error: null });
    } catch (error) { set({ error: messageOf(error) }); }
  },

  async connect() {
    if (started) return;
    started = true;
    await get().loadState();
    if (!started) return;
    const controller = new AbortController();
    stream = controller;
    void connectScheduleStream({
      signal: controller.signal,
      lastEventId: () => { const state = get(); return state.epoch === null ? null : `${state.epoch}:${state.revision}`; },
      onReady: (event) => { const state = get(); set({ error: null }); if (state.epoch === null || event.epoch !== state.epoch) void state.loadState(); },
      onChanged: (event) => get().applyChanged(event),
      onResync: () => { void get().loadState(); },
      onError: (error) => set({ error: messageOf(error) }),
    }).catch((error: unknown) => { if (!controller.signal.aborted) set({ error: messageOf(error) }); });
  },

  disconnect() { started = false; stream?.abort(); stream = null; },
  openAssistant() { set({ open: true }); void get().connect(); },
  closeAssistant() { set({ open: false }); },
  setView(view) { set({ view }); },
  setScope(scope) { set({ scope }); },
  selectItem(id) { set({ selectedId: id }); },
  setError(error) { set({ error }); },

  applyChanged(event) {
    const state = get();
    if (state.epoch === null || event.epoch !== state.epoch) { void state.loadState(); return; }
    if (event.revision <= state.revision) return;
    if (event.revision > state.revision + 1 || event.requiresResync) { void state.loadState(); return; }
    const next: Partial<ScheduleStore> = { revision: event.revision };
    const id = event.id ?? event.item?.id ?? event.project?.id ?? event.stage?.id ?? "";
    const put = <T extends { id: string }>(list: T[], item: T | null | undefined): T[] => !item || typeof item.id !== "string" ? list : list.some((x) => x.id === item.id) ? list.map((x) => (x.id === item.id ? { ...x, ...item } : x)) : [...list, item];
    if (event.entity === "item") {
      next.items = event.action === "deleted" ? state.items.filter((x) => x.id !== id) : put(state.items, event.item as ScheduleItem | null | undefined);
      if (event.action === "deleted" && state.selectedId === id) next.selectedId = null;
    } else if (event.entity === "project") next.projects = event.action === "deleted" ? state.projects.filter((x) => x.id !== id) : put(state.projects, event.project as ScheduleProject | null | undefined);
    else if (event.entity === "stage") next.stages = event.action === "deleted" ? state.stages.filter((x) => x.id !== id) : put(state.stages, event.stage as ScheduleStage | null | undefined);
    else if (event.entity === "workspace") next.workspace = event.action === "deleted" ? null : (event.workspace ?? state.workspace);
    else if (event.entity === "timer") next.activeTimer = event.action === "deleted" ? null : (event.activeTimer ?? null);
    set(next);
  },
}));
