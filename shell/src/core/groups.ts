import type { TranscriptRow } from "./transcript";

export type Category =
  | "read"
  | "search"
  | "write"
  | "edit"
  | "commands"
  | "subagents"
  | "plan"
  | "questions"
  | "tools";

/** 同数时的固定类序：read → search → write → edit → commands → subagents → plan → questions → tools。 */
const CATEGORY_ORDER: readonly Category[] = [
  "read",
  "search",
  "write",
  "edit",
  "commands",
  "subagents",
  "plan",
  "questions",
  "tools",
];

const TOOL_CATEGORY: Readonly<Record<string, Category>> = {
  read: "read",
  grep: "search",
  glob: "search",
  memory: "search",
  write: "write",
  edit: "edit",
  apply_patch: "edit",
  bash: "commands",
  subagent: "subagents",
  todo: "plan",
  get_todos: "plan",
  todo_write: "plan",
  get_goal: "plan",
  create_goal: "plan",
  update_goal: "plan",
  ask_user: "questions",
};

const RUNNING_LABEL: Readonly<Record<Category, string>> = {
  read: "正在读取文件",
  search: "正在搜索代码",
  write: "正在写入文件",
  edit: "正在编辑文件",
  commands: "正在运行命令",
  subagents: "正在协调子代理",
  plan: "正在更新计划",
  questions: "等待你的操作",
  tools: "正在调用工具",
};

const END_LABEL: Readonly<Record<Category, string>> = {
  read: "已读取文件",
  search: "已搜索代码",
  write: "已写入文件",
  edit: "已编辑文件",
  commands: "已执行命令",
  subagents: "已协调子代理",
  plan: "已更新计划",
  questions: "已提问",
  tools: "已调用工具",
};

/** 轮级父行：一轮的全部过程统计与在跑工具分类。 */
export interface TurnGroupRow {
  kind: "turn-group";
  turn: number;
  seq: number;
  running: boolean;
  startedAt: string | null;
  endedAt: string | null;
  steps: number;
  toolCalls: number;
  counts: Partial<Record<Category, number>>;
  stats: { editedPaths: string[]; readFiles: number; commands: number };
  liveCategory: Category | null;
  /** 该轮有工具被沙箱/工作区边界拦下：标题行给「被沙箱拦截」。 */
  blocked?: boolean;
  /** 内核 `turn/end.stop_reason`：收口状态不止「完成」一种。 */
  stopReason: string | null;
}

/**
 * 步骤级父行：一轮里的一次 `step/start`（内核的一次模型请求 + 一批工具）。
 * 该步的动作行是它的子行；步骤在轮内从 1 起编号。
 */
export interface StepGroupRow {
  kind: "step-group";
  step: number;
  turn: number;
  seq: number;
  running: boolean;
  toolCalls: number;
  hasText: boolean;
}

export function categoryOf(toolName: string): Category {
  return TOOL_CATEGORY[toolName] ?? "tools";
}

function orderedCategories(counts: Partial<Record<Category, number>>): Category[] {
  return CATEGORY_ORDER.filter((category) => (counts[category] ?? 0) > 0).sort(
    (left, right) => (counts[right] ?? 0) - (counts[left] ?? 0),
  );
}

/** 一轮里占比最高的工具分类：轮标题的图标按它取（没有工具时是 `null`）。 */
export function dominantCategory(
  counts: Partial<Record<Category, number>>,
): Category | null {
  return orderedCategories(counts)[0] ?? null;
}

function withoutLeadingEnded(label: string): string {
  return label.startsWith("已") ? label.slice(1) : label;
}

function aggregate(counts: Partial<Record<Category, number>>): string {
  const labels = orderedCategories(counts).map((category) => END_LABEL[category]);
  if (labels.length === 0) return "分析";
  if (labels.length === 1) return labels[0];
  if (labels.length === 2) return `${labels[0]}和${withoutLeadingEnded(labels[1])}`;
  const top = labels.slice(0, 3);
  const joined = `${top.slice(0, -1).join("、")}和${top[top.length - 1]}`;
  return labels.length > 3 ? `${joined}等` : joined;
}

/**
 * 轮级父行标题。运行中取在跑工具的运行标签（相位词由组件用 `derivePhase` 提供，
 * 这里不拼「正在思考下一步」），结束态按分类计数聚合，计数不进标题。
 */
export function titleOf(row: TurnGroupRow): string {
  if (row.running) {
    return row.liveCategory === null ? "正在分析请求" : RUNNING_LABEL[row.liveCategory];
  }
  return aggregate(row.counts);
}

/**
 * 轮收口状态文案。内核 `turn/end.stop_reason` 有多种：只有
 * `MODEL_COMPLETED` / `TOOL_CALLS` 算正常收尾，其余各自说清为什么停。
 */
const STOP_LABEL: Readonly<Record<string, string>> = {
  MAX_STEPS: "已达步数上限",
  FENCE_DENIED: "被围栏拒绝",
  ABORTED: "已中止",
  PROVIDER_ERROR: "模型出错",
  NETWORK_ERROR: "无法联网",
  CONTEXT_WINDOW_EXCEEDED: "上下文超限",
};

export function stopLabelOf(stopReason: string | null): string {
  if (stopReason === null) return "已完成";
  return STOP_LABEL[stopReason] ?? "已完成";
}

export type CanvasEntry =
  | { kind: "row"; row: TranscriptRow }
  | { kind: "group-child"; row: TranscriptRow; turn: number }
  | { kind: "group-footer"; view: TurnGroupRow; open: boolean; hasProcess: boolean };

/** 轮的子行：思考、工具、被打断尝试、静态「已重试」。消息与围栏永不折叠。 */
function isChildRow(row: TranscriptRow): boolean {
  return (
    row.kind === "reasoning" ||
    row.kind === "tool" ||
    row.kind === "attempt" ||
    row.kind === "retry"
  );
}

/**
 * 画布条目：按输入顺序产出每轮的 `row` 与（展开时的）`group-child`，
 * 该轮最后恒产出一个 `group-footer`。所有轮默认不在 `open` 内。
 *
 * `step/start` 只在内核日志里分层，画布不再为它单起一行：步骤行没有独立语义，
 * 直接摊平成轮过程里的动作行，折扣由轮标题承担。
 */
export function groupCanvas(
  rows: readonly TranscriptRow[],
  open: ReadonlySet<number>,
): CanvasEntry[] {
  const entries: CanvasEntry[] = [];
  let current: TurnGroupRow | null = null;
  // 一轮的条目先缓冲：标题行在轮首，展开体紧随标题，而不是挂到轮尾。
  let pending: CanvasEntry[] = [];
  // 过程行是否存在与是否展开无关：折叠的轮也要留一个可点的标题行。
  let hasProcess = false;
  const turnOpen = () => current !== null && open.has(current.turn);
  const closeTurn = () => {
    if (current === null) return;
    // 用户消息在事件流里紧跟 turn/start，但视觉上必须排在轮标题之前。
    const leading: CanvasEntry[] = [];
    while (
      pending.length > 0 &&
      pending[0]?.kind === "row" &&
      pending[0].row.kind === "message" &&
      pending[0].row.role === "user"
    ) {
      const head = pending.shift();
      if (head !== undefined) leading.push(head);
    }
    entries.push(...leading);
    entries.push({ kind: "group-footer", view: current, open: open.has(current.turn), hasProcess });
    entries.push(...pending);
    current = null;
    pending = [];
    hasProcess = false;
  };
  for (const row of rows) {
    if (row.kind === "turn-group") {
      closeTurn();
      current = row;
      continue;
    }
    if (row.kind === "step-group") continue;
    if (current !== null && isChildRow(row)) {
      hasProcess = true;
      if (!turnOpen()) continue;
      pending.push({ kind: "group-child", row, turn: current.turn });
      continue;
    }
    if (current === null) {
      entries.push({ kind: "row", row });
      continue;
    }
    pending.push({ kind: "row", row });
  }
  closeTurn();
  return entries;
}
