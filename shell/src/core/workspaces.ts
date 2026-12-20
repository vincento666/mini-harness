/**
 * 工作区实体与新建会话请求体的纯解析。
 *
 * 「工作区」是壳侧实体（目录 + 它自己的新建会话默认值）；会话的 `workspace` 字段
 * 是宿主返回的目录字符串。归属判定只做规范化字符串比较，不碰浏览器存储与 DOM。
 */

export type Preset = "standard" | "readonly" | "full";

/** preset → 双轴；capabilities 未双开时回落 standard。 */
export const PRESET_AXES: Readonly<
  Record<Preset, { sandbox: "read-only" | "workspace-write" | "danger-full-access"; approval: "ask" | "auto" }>
> = {
  standard: { sandbox: "workspace-write", approval: "ask" },
  readonly: { sandbox: "read-only", approval: "ask" },
  full: { sandbox: "danger-full-access", approval: "auto" },
};

export interface WorkspaceDefaults {
  preset: Preset;
  profile?: string;
  provider?: string;
  model?: string;
  base_url?: string;
  api_key_env?: string;
  proxy?: string;
  fixture?: string;
  append_system_prompt?: string;
  max_steps?: number;
  window?: number;
  reserve?: number;
  /** 工具联网权限：缺键即开启。 */
  network_access?: boolean;
}

export interface Workspace {
  id: string;
  path: string;
  title: string;
  defaults: WorkspaceDefaults;
  createdAt: string;
}

export interface WorkspaceState {
  version: 1;
  workspaces: Workspace[];
  order: string[];
  /** 最后一次选中的工作区；删键 = 未选中。 */
  lastSelectedWorkspaceId?: string;
}

/** 全局默认配置的结构视图（`runtime/prefs.ts` 的 `Settings` 满足它）。 */
export interface PlanProfile {
  name: string;
  provider: string;
  model: string;
  base_url: string;
  api_key_env: string;
  proxy: string;
  window?: number;
  reserve?: number;
}

export interface PlanSettings {
  profiles: PlanProfile[];
  /** 宿主侧 provider id：给了就只传它，端点四项由宿主按记录填。 */
  default_provider_id?: string;
  defaults: {
    preset: Preset;
    max_steps?: number;
    window?: number;
    reserve?: number;
    workspace?: string;
    network_access?: boolean;
  };
}

/** `health.capabilities` 里与本模块相关的两项。 */
export interface PlanCapabilities {
  allow_danger_full_access: boolean;
  allow_auto_approval: boolean;
}

export interface SessionBody {
  sandbox: "read-only" | "workspace-write" | "danger-full-access";
  approval: "ask" | "auto";
  provider?: string;
  provider_id?: string;
  model?: string;
  base_url?: string;
  api_key_env?: string;
  proxy?: string;
  fixture?: string;
  append_system_prompt?: string;
  max_steps?: number;
  window?: number;
  reserve?: number;
  /** 工具联网权限：不传时宿主按开启处理。 */
  network_access?: boolean;
  /** 只在目标工作区非 null 时出现，恒等于 `workspace.path`。 */
  workspace?: string;
  /** 思考强度：缺省按模型默认档。 */
  reasoning_effort?: string;
}

/** 门户 composer 的显式选择：给 `provider_id` 或端点四项，二选一。 */
export interface SessionProviderOverride {
  provider_id?: string;
  provider?: string;
  model?: string;
  base_url?: string;
  api_key_env?: string;
  window?: number;
  reserve?: number;
  reasoning_effort?: string;
}

export interface SessionOverrides {
  provider?: SessionProviderOverride;
  permission?: { sandbox: SessionBody["sandbox"]; approval: SessionBody["approval"] };
}

export interface SessionBodyPlan {
  body: SessionBody;
  /** 非空即表示预设被回落，需要提示。 */
  fallbackReason: string | null;
}

const FALLBACK_REASON = "完全访问未开放，需要服务端开启相应权限";

function firstText(...values: Array<string | undefined>): string | undefined {
  for (const value of values) {
    if (value !== undefined && value.trim() !== "") return value;
  }
  return undefined;
}

function firstNumber(...values: Array<number | undefined>): number | undefined {
  for (const value of values) {
    if (value !== undefined) return value;
  }
  return undefined;
}

/**
 * 两级解析：工作区 `defaults` → 全局默认 `Settings` → 宿主默认（不传键）。
 * 目标为 null（「未分组」）时用 `settings.defaults.workspace`；它也没配才不生成
 * `workspace` 键（宿主按会话自动生成目录）。
 */
export function planSessionBody(
  workspace: Workspace | null,
  settings: PlanSettings,
  capabilities: PlanCapabilities | null,
  selection: SessionOverrides | null = null,
): SessionBodyPlan {
  const overrides = workspace?.defaults;
  const chosen = selection?.provider;
  const profile =
    settings.profiles.find((item) => item.name === overrides?.profile) ?? settings.profiles[0];
  const preset = overrides?.preset ?? settings.defaults.preset;
  const fullAllowed =
    capabilities !== null &&
    capabilities.allow_danger_full_access &&
    capabilities.allow_auto_approval;
  // 门户显式选了权限就不再按预设回落：它本来就是人刚刚点的结果。
  const fallbackReason =
    selection?.permission === undefined && preset === "full" && !fullAllowed
      ? FALLBACK_REASON
      : null;
  const axes =
    selection?.permission ?? PRESET_AXES[fallbackReason === null ? preset : "standard"];

  const body: SessionBody = { sandbox: axes.sandbox, approval: axes.approval };
  if (chosen !== undefined && chosen.provider_id !== undefined) {
    // 宿主侧 provider：端点与 token 只从记录读，请求体不再带这四项（互斥）。
    body.provider_id = chosen.provider_id;
  } else if (chosen !== undefined) {
    if (chosen.provider !== undefined) body.provider = chosen.provider;
    if (chosen.model !== undefined) body.model = chosen.model;
    if (chosen.base_url !== undefined) body.base_url = chosen.base_url;
    if (chosen.api_key_env !== undefined) body.api_key_env = chosen.api_key_env;
    if (chosen.reasoning_effort !== undefined) {
      body.reasoning_effort = chosen.reasoning_effort;
    }
  } else {
    const providerId = firstText(settings.default_provider_id);
    const provider = firstText(overrides?.provider, profile?.provider);
    const model = firstText(overrides?.model, profile?.model);
    const baseUrl = firstText(overrides?.base_url, profile?.base_url);
    const apiKeyEnv = firstText(overrides?.api_key_env, profile?.api_key_env);
    const proxy = firstText(overrides?.proxy, profile?.proxy);
    if (providerId !== undefined) {
      body.provider_id = providerId;
    } else {
      if (provider !== undefined) body.provider = provider;
      if (model !== undefined) body.model = model;
      if (baseUrl !== undefined) body.base_url = baseUrl;
      if (apiKeyEnv !== undefined) body.api_key_env = apiKeyEnv;
      if (proxy !== undefined) body.proxy = proxy;
    }
  }
  const fixture = firstText(overrides?.fixture);
  const append = firstText(overrides?.append_system_prompt);
  if (fixture !== undefined) body.fixture = fixture;
  if (append !== undefined) body.append_system_prompt = append;
  const maxSteps = firstNumber(overrides?.max_steps, settings.defaults.max_steps);
  // 窗口是模型配置的一部分：门户选择 → 工作区 → 选中档案 → 全局默认（design §7.1）。
  const windowSize = firstNumber(
    chosen?.window,
    overrides?.window,
    profile?.window,
    settings.defaults.window,
  );
  const reserve = firstNumber(
    chosen?.reserve,
    overrides?.reserve,
    profile?.reserve,
    settings.defaults.reserve,
  );
  if (maxSteps !== undefined) body.max_steps = maxSteps;
  if (windowSize !== undefined) body["window"] = windowSize;
  if (reserve !== undefined) body.reserve = reserve;
  // 工作区覆盖全局默认；两者都没给时不传键，宿主按开启处理。
  const networkAccess = overrides?.network_access ?? settings.defaults.network_access;
  if (networkAccess !== undefined) body.network_access = networkAccess;
  if (workspace !== null) {
    body.workspace = workspace.path;
  } else {
    const fallback = normalizePath(settings.defaults.workspace ?? "");
    if (fallback !== null) body.workspace = fallback;
  }
  return { body, fallbackReason };
}

/** 会话条目的结构视图（`runtime/types.ts` 的 `SessionEntry` 满足它）。 */
export interface SessionLike {
  session_id: string;
  title: string;
  status: string;
  workspace: string;
  created_at: string;
  depth: number;
}

export interface SessionGroup<T extends SessionLike = SessionLike> {
  /** 工作区 id；「未分组」恒为 `"ungrouped"`。 */
  key: string;
  title: string;
  /** 工作区 path；「未分组」为 null。 */
  path: string | null;
  items: T[];
  total: number;
}

/** `"CODE: detail"` → 码 + 人话；未知码归 `UNKNOWN`。 */
export function classifyCreateError(message: string): { code: string; human: string } {
  const matched = /^\s*([A-Z][A-Z0-9_]*)\s*:\s*(.*)$/.exec(message);
  if (matched === null) return { code: "UNKNOWN", human: "请求失败" };
  const code = matched[1]!;
  const detail = matched[2]!.trim();
  if (code === "INVALID_ARGUMENT") {
    return { code, human: detail === "" ? "宿主拒绝了这次创建请求" : `宿主拒绝了这次创建请求：${detail}` };
  }
  return { code, human: detail === "" ? "请求失败" : detail };
}

/**
 * 按 `order` 列出各工作区（含空组），末尾派生「未分组」组（仅当它有会话）。
 * `depth > 0` 的子会话在这里过滤，是唯一落点。
 * `sort = "recent"`（默认）按最近更新排；`"manual"` 保留工作区顺序与会话创建顺序。
 */
export function groupSessions<T extends SessionLike>(
  sessions: readonly T[],
  state: WorkspaceState,
  sort: "recent" | "manual" = "recent",
): SessionGroup<T>[] {
  const byPath = new Map<string, T[]>();
  const ungrouped: T[] = [];
  const declaredOrder = (id: string) => {
    const at = state.order.indexOf(id);
    return at < 0 ? Number.MAX_SAFE_INTEGER : at;
  };
  let ordered = [...state.workspaces].sort((left, right) => declaredOrder(left.id) - declaredOrder(right.id));
  for (const session of sessions) {
    if (session.depth > 0) continue;
    const owner = workspaceForSession(state, session.workspace);
    if (owner === null) {
      ungrouped.push(session);
      continue;
    }
    const items = byPath.get(owner.id) ?? [];
    items.push(session);
    byPath.set(owner.id, items);
  }
  const newestFirst = (left: T, right: T) => right.created_at.localeCompare(left.created_at);
  const insertOrder = (left: T, right: T) => left.created_at.localeCompare(right.created_at);
  if (sort === "recent") {
    // 最近更新：有会话的组按最新一条会话排，空组保持手动顺序垫底。
    const latest = (workspaceId: string) =>
      (byPath.get(workspaceId) ?? []).reduce(
        (newest, item) => (item.created_at > newest ? item.created_at : newest),
        "",
      );
    ordered = ordered
      .map((workspace, position) => ({ workspace, position, at: latest(workspace.id) }))
      .sort((left, right) => {
        if (left.at === right.at) return left.position - right.position;
        if (left.at === "") return 1;
        if (right.at === "") return -1;
        return right.at.localeCompare(left.at);
      })
      .map((entry) => entry.workspace);
  }
  const groups: SessionGroup<T>[] = ordered.map((workspace) => {
    const items = (byPath.get(workspace.id) ?? []).sort(sort === "recent" ? newestFirst : insertOrder);
    return {
      key: workspace.id,
      title: workspace.title.trim() === "" ? workspace.path.split("/").filter(Boolean).at(-1) ?? workspace.path : workspace.title,
      path: workspace.path,
      items,
      total: items.length,
    };
  });
  const items = ungrouped.sort(sort === "recent" ? newestFirst : insertOrder);
  groups.push({ key: "ungrouped", title: "未分组", path: null, items, total: items.length });
  return groups;
}

/** 列表切片（不是 durable 投影分页）。 */
export function sliceGroup<T>(items: readonly T[], limit: number): T[] {
  return items.slice(0, limit);
}

/** `trim` + 去尾斜杠；非 `/` 开头返回 `null`（不做 realpath）。 */
export function normalizePath(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed.startsWith("/")) return null;
  const stripped = trimmed.replace(/\/+$/, "");
  return stripped === "" ? "/" : stripped;
}

/** 同路径更新：保留 `id` / `createdAt`，`defaults` 按键合并。 */
export function upsertWorkspace(state: WorkspaceState, next: Workspace): WorkspaceState {
  const path = normalizePath(next.path) ?? next.path;
  const index = state.workspaces.findIndex((item) => normalizePath(item.path) === path);
  if (index < 0) {
    return {
      ...state,
      workspaces: [...state.workspaces, { ...next, path }],
      order: [...state.order, next.id],
    };
  }
  const existing = state.workspaces[index]!;
  const merged: Workspace = {
    id: existing.id,
    path,
    title: next.title,
    defaults: { ...existing.defaults, ...next.defaults },
    createdAt: existing.createdAt,
  };
  return {
    ...state,
    workspaces: state.workspaces.map((item, at) => (at === index ? merged : item)),
  };
}

export function removeWorkspace(state: WorkspaceState, id: string): WorkspaceState {
  return {
    ...state,
    workspaces: state.workspaces.filter((item) => item.id !== id),
    order: state.order.filter((item) => item !== id),
    lastSelectedWorkspaceId:
      state.lastSelectedWorkspaceId === id ? undefined : state.lastSelectedWorkspaceId,
  };
}

/** 会话的 `workspace` 目录字符串 → 工作区实体；不匹配返回 `null`。 */
export function workspaceForSession(
  state: WorkspaceState,
  sessionWorkspace: string,
): Workspace | null {
  const path = normalizePath(sessionWorkspace);
  if (path === null) return null;
  return state.workspaces.find((item) => normalizePath(item.path) === path) ?? null;
}
