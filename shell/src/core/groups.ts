import { formatElapsed } from "./elapsed";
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

/** 步骤的折叠键：轮内唯一，跨会话不冲突（`turn:step`）。 */
export function stepKeyOf(row: { turn: number; step: number }): string {
  return `${row.turn}:${row.step}`;
}

/** 步骤标题的元信息：工具数与有无正文，零项省略。 */
export function stepMetaOf(row: StepGroupRow): string {
  const parts = [
    row.toolCalls > 0 ? `${row.toolCalls} 个工具` : null,
    row.hasText ? "有正文" : null,
  ].filter((item): item is string => item !== null);
  return parts.length === 0 ? "无输出" : parts.join(" · ");
}

export function categoryOf(toolName: string): Category {
  return TOOL_CATEGORY[toolName] ?? "tools";
}

/** 结束态标签：子行标题（`标签 · 工具名`）与轮级聚合标题共用同一套字符串。 */
export function closedLabel(category: Category): string {
  return END_LABEL[category];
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
  if (labels.length === 0) return "已完成分析";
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

/** 轮级父行元信息（结束态）：用时 + 步数 + 工具调用 + 该轮统计（零项省略）。 */
export function metaOf(row: TurnGroupRow): string {
  const started = row.startedAt === null ? Number.NaN : Date.parse(row.startedAt);
  const ended = row.endedAt === null ? Number.NaN : Date.parse(row.endedAt);
  const duration =
    Number.isNaN(started) || Number.isNaN(ended) ? 0 : Math.max(0, ended - started);
  const stats = [
    row.stats.editedPaths.length > 0 ? `已编辑 ${row.stats.editedPaths.length} 个文件` : null,
    row.stats.readFiles > 0 ? `已读取 ${row.stats.readFiles} 个文件` : null,
    row.stats.commands > 0 ? `已执行 ${row.stats.commands} 条命令` : null,
  ].filter((item): item is string => item !== null);
  return [
    `用时 ${formatElapsed(duration)}`,
    `${row.steps} 步`,
    `${row.toolCalls} 次工具调用`,
    ...stats,
  ].join(" · ");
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
  TEAM_BUDGET_EXCEEDED: "团队预算超限",
};

export function stopLabelOf(stopReason: string | null): string {
  if (stopReason === null) return "已完成";
  return STOP_LABEL[stopReason] ?? "已完成";
}

export function endLabelOf(row: TurnGroupRow): string {
  if (row.blocked === true) return "被沙箱拦截";
  return stopLabelOf(row.stopReason);
}

export type CanvasEntry =
  | { kind: "row"; row: TranscriptRow }
  | { kind: "group-child"; row: TranscriptRow; turn: number }
  | { kind: "group-footer"; view: TurnGroupRow; open: boolean }
  | { kind: "step-child"; row: TranscriptRow; turn: number; step: number }
  | { kind: "step-footer"; view: StepGroupRow; turn: number; open: boolean };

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
 * 轮内再按 `step/start` 分一层：`step-footer` 排在它那一步的动作行之前，
 * 步骤折叠时动作行整段丢弃。消息、工件、围栏不归步骤，仍按时间顺序留在轮体里。
 */
export function groupCanvas(
  rows: readonly TranscriptRow[],
  open: ReadonlySet<number>,
  stepOverrides: ReadonlyMap<string, boolean> = new Map<string, boolean>(),
): CanvasEntry[] {
  const entries: CanvasEntry[] = [];
  let current: TurnGroupRow | null = null;
  let currentStep: StepGroupRow | null = null;
  // 一轮的条目先缓冲：标题行在轮首，展开体紧随标题，而不是挂到轮尾；
  // 步骤同理，标题排在它那一步的子行之前。
  let pending: CanvasEntry[] = [];
  let stepPending: CanvasEntry[] = [];
  // 步骤进行中到达的轮级行（消息、工件等）：排在步骤块之后，但不能让工具行掉到轮体里。
  let stepTail: CanvasEntry[] = [];
  const turnOpen = () => current !== null && open.has(current.turn);
  const closeStep = () => {
    if (currentStep === null) return;
    pending.push({
      kind: "step-footer",
      view: currentStep,
      turn: currentStep.turn,
      open: stepOverrides.get(stepKeyOf(currentStep)) ?? currentStep.running,
    });
    pending.push(...stepPending);
    pending.push(...stepTail);
    currentStep = null;
    stepPending = [];
    stepTail = [];
  };
  const closeTurn = () => {
    if (current === null) return;
    closeStep();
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
    entries.push({ kind: "group-footer", view: current, open: open.has(current.turn) });
    entries.push(...pending);
    current = null;
    currentStep = null;
    pending = [];
    stepPending = [];
    stepTail = [];
  };
  for (const row of rows) {
    if (row.kind === "turn-group") {
      closeTurn();
      current = row;
      continue;
    }
    if (row.kind === "step-group") {
      if (current === null) {
        entries.push({ kind: "row", row });
        continue;
      }
      closeStep();
      if (turnOpen()) currentStep = row;
      continue;
    }
    if (current !== null && isChildRow(row)) {
      if (!turnOpen()) continue;
      if (currentStep !== null) {
        // 步骤默认折叠，正在执行的那一步默认展开；用户手动开合优先。
        if (stepOverrides.get(stepKeyOf(currentStep)) ?? currentStep.running) {
          stepPending.push({ kind: "step-child", row, turn: current.turn, step: currentStep.step });
        }
        continue;
      }
      pending.push({ kind: "group-child", row, turn: current.turn });
      continue;
    }
    if (current === null) {
      entries.push({ kind: "row", row });
      continue;
    }
    // 轮体里不属于步骤的行（消息、工件、围栏）：步骤还开着就先挂它后面，
    // 免得「文本先到、工具后到」时工具行掉到步骤外。
    if (currentStep !== null) stepTail.push({ kind: "row", row });
    else pending.push({ kind: "row", row });
  }
  closeTurn();
  return entries;
}
