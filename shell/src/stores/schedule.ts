import { create } from "zustand";
import { ApiError } from "../runtime/http";
import { connectScheduleStream, createScheduleItem, decideProposal, fetchPendingProposals, fetchScheduleState, itemSnapshot, timerAction, updateScheduleItem, type ActiveTimer, type ScheduleCalMode, type ScheduleChanged, type ScheduleItem, type ScheduleItemCreate, type ScheduleItemPatch, type ScheduleProject, type ScheduleProposal, type ScheduleScope, type ScheduleStage, type ScheduleView } from "../runtime/schedule";

export interface ScheduleUndo { itemId: string; before: ScheduleItemPatch; }
interface ScheduleStore {
  open: boolean; assistantSessionId: string | null; epoch: string | null; revision: number; workspace: Record<string, unknown> | null;
  today: string; rangeStart: string; rangeEnd: string; projects: ScheduleProject[]; items: ScheduleItem[]; stages: ScheduleStage[];
  activeTimer: ActiveTimer | null; pendingProposals: ScheduleProposal[]; selectedId: string | null; undoStack: ScheduleUndo[];
  view: ScheduleView; calMode: ScheduleCalMode; scope: ScheduleScope; inboxOpen: boolean; error: string | null;
  connect: () => Promise<void>; disconnect: () => void; loadState: () => Promise<void>; openAssistant: () => void; closeAssistant: () => void;
  setView: (view: ScheduleView) => void; setCalMode: (mode: ScheduleCalMode) => void; setScope: (scope: ScheduleScope) => void; selectItem: (id: string | null) => void; toggleInbox: () => void; loadPending: () => Promise<void>;
  writeItem: (id: string, patch: ScheduleItemPatch) => Promise<boolean>; createItem: (body: ScheduleItemCreate) => Promise<boolean>; undo: () => Promise<void>; timer: (action: "start" | "pause" | "resume" | "stop", itemId?: string) => Promise<void>; decide: (proposalId: string, operationId: string, action: "approve" | "reject") => Promise<void>;
  applyChanged: (event: ScheduleChanged) => void; setError: (error: string | null) => void;
}

const messageOf = (error: unknown): string => error instanceof ApiError ? `${error.code}: ${error.detail}` : "请求失败";
const upsert = (list: ScheduleItem[], item: ScheduleItem): ScheduleItem[] => list.some((x) => x.id === item.id) ? list.map((x) => (x.id === item.id ? { ...x, ...item } : x)) : [...list, item];
let stream: AbortController | null = null;
let started = false;

export const useScheduleStore = create<ScheduleStore>((set, get) => ({
  open: false, assistantSessionId: null, epoch: null, revision: 0, workspace: null,
  today: "", rangeStart: "", rangeEnd: "", projects: [], items: [], stages: [],
  activeTimer: null, pendingProposals: [], selectedId: null, undoStack: [],
  view: "matrix", calMode: "month", scope: "mine", inboxOpen: false, error: null,

  async loadState() {
    try {
      const snapshot = await fetchScheduleState();
      const { state } = snapshot;
      set({ epoch: snapshot.epoch, revision: snapshot.revision, workspace: state.workspace ?? null, today: state.today ?? "", rangeStart: state.rangeStart ?? state.today ?? "", rangeEnd: state.rangeEnd ?? "", projects: state.projects ?? [], items: state.items ?? [], stages: state.stages ?? [], activeTimer: state.activeTimer ?? null, error: null });
    } catch (error) { set({ error: messageOf(error) }); }
  },

  async loadPending() {
    try { const result = await fetchPendingProposals(); set({ pendingProposals: result.proposals }); } catch { /* 待确认区可空，不打断主视图 */ }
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
  setCalMode(calMode) { set({ calMode }); },
  setScope(scope) { set({ scope }); },
  selectItem(id) { set({ selectedId: id }); },
  toggleInbox() { const inboxOpen = !get().inboxOpen; set({ inboxOpen }); if (inboxOpen) void get().loadPending(); },
  setError(error) { set({ error }); },

  async writeItem(id, patch) {
    const state = get(), current = state.items.find((x) => x.id === id);
    if (!current) return false;
    try { const result = await updateScheduleItem(id, patch, current.version); set({ items: upsert(get().items, result.item?.id ? result.item : { ...current, ...patch }), undoStack: [...get().undoStack, { itemId: id, before: itemSnapshot(current) }], error: null, epoch: result.epoch || state.epoch, revision: Math.max(state.revision, result.revision) }); return true; }
    catch (error) { set({ error: messageOf(error) }); return false; }
  },

  async createItem(body) {
    const state = get();
    try { const result = await createScheduleItem(body); set({ items: upsert(get().items, result.item), error: null, epoch: result.epoch || state.epoch, revision: Math.max(state.revision, result.revision) }); return true; }
    catch (error) { set({ error: messageOf(error) }); return false; }
  },

  async undo() {
    const state = get(), entry = state.undoStack[state.undoStack.length - 1];
    if (!entry) return;
    const current = state.items.find((x) => x.id === entry.itemId);
    if (!current) { set({ undoStack: state.undoStack.slice(0, -1) }); return; }
    try { const result = await updateScheduleItem(entry.itemId, entry.before, current.version); set({ items: upsert(get().items, result.item?.id ? result.item : { ...current, ...entry.before }), undoStack: state.undoStack.slice(0, -1), error: null, epoch: result.epoch || state.epoch, revision: Math.max(state.revision, result.revision) }); }
    catch (error) { set({ error: messageOf(error) }); }
  },

  async timer(action, itemId) {
    try { const result = await timerAction(action, itemId), state = get(); set({ activeTimer: result.activeTimer, items: result.item ? upsert(state.items, result.item) : state.items, error: null, epoch: result.epoch || state.epoch, revision: Math.max(state.revision, result.revision) }); }
    catch (error) { set({ error: messageOf(error) }); }
  },

  async decide(proposalId, operationId, action) {
    try {
      const result = await decideProposal(proposalId, operationId, action), state = get(), rest = state.pendingProposals.filter((p) => p.id !== proposalId), remaining = (result.proposal?.operations ?? []).filter((op) => op.state === "pending");
      set({ pendingProposals: result.proposal && remaining.length > 0 ? [...rest, { ...result.proposal, operations: remaining }] : rest, items: result.item ? upsert(state.items, result.item) : state.items, error: null, epoch: result.epoch || state.epoch, revision: Math.max(state.revision, result.revision) });
    } catch (error) { set({ error: messageOf(error) }); }
  },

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
    else if (event.entity === "proposal") { const rest = state.pendingProposals.filter((p) => p.id !== (event.id ?? event.proposal?.id)); next.pendingProposals = event.action === "deleted" || !event.proposal || event.proposal.state === "applied" || event.proposal.state === "rejected" ? rest : [...rest, event.proposal]; }
    set(next);
  },
}));
