import type { EventRecord } from "./events";

export type Phase =
  | "approval"
  | "question"
  | "retry"
  | "tool"
  | "thinking"
  | "planning"
  | "generating"
  | "awaiting";

export interface PhaseView {
  phase: Phase;
  text: string;
  detail: string | null;
  seq: number | null;
}

interface ToolRun {
  name: string;
  args: Record<string, unknown>;
  seq: number;
}

interface StepFlags {
  seq: number;
  last: "reasoning" | "text" | "planning" | null;
  responded: boolean;
}

function firstLine(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const line = value.split("\n").find((item) => item.trim() !== "");
  return line === undefined ? null : line.trim();
}

function argText(args: Record<string, unknown>, key: string): string | null {
  return firstLine(args[key]);
}

/** 工具调用的相位词与参数摘要；子行标题与相位行共用这一套映射。 */
export function toolPhase(tool: {
  name: string;
  args: Record<string, unknown>;
}): { text: string; detail: string | null } {
  const name = tool.name;
  if (name === "read") return { text: "正在读取文件", detail: argText(tool.args, "file_path") ?? argText(tool.args, "path") };
  if (name === "grep" || name === "glob") {
    return {
      text: "正在搜索",
      detail: argText(tool.args, "pattern") ?? argText(tool.args, "path"),
    };
  }
  if (name === "write" || name === "edit") {
    return {
      text: "正在写入文件",
      detail: argText(tool.args, "file_path") ?? argText(tool.args, "path"),
    };
  }
  if (name === "bash") return { text: "正在运行命令", detail: argText(tool.args, "command") };
  if (name === "subagent") return { text: "子代理执行中", detail: argText(tool.args, "task") };
  if (name === "memory") {
    return { text: "正在搜索", detail: argText(tool.args, "topic") ?? argText(tool.args, "action") };
  }
  return { text: `正在执行 ${name}`, detail: null };
}

/**
 * 从 durable 记录推导「当前最新未完成事实」对应的相位。
 * 优先级：审批/问答 > 重试 > 运行中工具 > 思考/规划/生成 > 等首 token。
 */
export function derivePhase(
  records: readonly EventRecord[],
  decidedApprovals?: ReadonlySet<string>,
): PhaseView | null {
  const approvals = new Map<string, { name: string; seq: number }>();
  const questions = new Map<string, { question: string; seq: number }>();
  const retries = new Map<string, { attempt: number; seq: number }>();
  const tools = new Map<string, ToolRun>();
  const steps = new Map<string, StepFlags>();
  let latestStep: string | null = null;

  for (const record of records) {
    const payload = record.payload;
    const stepId = typeof payload.step_id === "string" ? payload.step_id : null;

    switch (record.type) {
      case "turn/end": {
        // 轮收尾后不再有「进行中的相位」：取消/正常结束都必须让状态行退场。
        retries.clear();
        tools.clear();
        approvals.clear();
        questions.clear();
        latestStep = null;
        break;
      }
      case "model/request": {
        if (stepId === null) break;
        latestStep = stepId;
        steps.set(stepId, {
          seq: record.seq,
          last: null,
          responded: false,
        });
        retries.delete(stepId);
        break;
      }
      case "assistant/chunk": {
        if (stepId === null) break;
        const flags = steps.get(stepId);
        if (flags === undefined) break;
        if (payload.type === "reasoning-delta") flags.last = "reasoning";
        else if (payload.type === "text-delta") flags.last = "text";
        else if (
          payload.type === "tool-call-delta" ||
          (payload.type === "block-start" && payload.kind === "tool-call")
        ) {
          flags.last = "planning";
        }
        break;
      }
      case "model/retry": {
        if (stepId === null) break;
        const attempt = typeof payload.attempt === "number" ? payload.attempt : 1;
        retries.set(stepId, { attempt, seq: record.seq });
        break;
      }
      case "model/attempt":
      case "step/end": {
        if (stepId !== null) retries.delete(stepId);
        break;
      }
      case "model/response": {
        if (stepId !== null) {
          retries.delete(stepId);
          const flags = steps.get(stepId);
          if (flags !== undefined) flags.responded = true;
        }
        break;
      }
      case "tool/call": {
        const callId = payload.tool_call_id;
        const name = payload.name;
        if (typeof callId !== "string" || typeof name !== "string") break;
        const args =
          typeof payload.arguments === "object" && payload.arguments !== null
            ? (payload.arguments as Record<string, unknown>)
            : {};
        tools.set(callId, { name, args, seq: record.seq });
        break;
      }
      case "tool/result":
      case "tool/cancelled": {
        const callId = payload.tool_call_id;
        if (typeof callId === "string") tools.delete(callId);
        break;
      }
      case "approval/request": {
        const callId = payload.tool_call_id;
        if (typeof callId !== "string") break;
        // 确认卡凭证消费的 approval/request 不是待审批条（人已在卡上批准），相位不算等待审批。
        if (payload.source === "plan_card") break;
        // 本地已裁决但 durable 结论还没落盘：不再算「等待你的审批」，相位落回工具/生成。
        if (decidedApprovals?.has(callId) === true) break;
        approvals.set(callId, {
          name: typeof payload.name === "string" ? payload.name : "工具",
          seq: record.seq,
        });
        break;
      }
      case "approval/response": {
        const callId = payload.tool_call_id;
        if (typeof callId === "string") approvals.delete(callId);
        break;
      }
      case "question/asked": {
        const questionId = payload.question_id;
        if (typeof questionId !== "string") break;
        questions.set(questionId, {
          question: typeof payload.question === "string" ? payload.question : "",
          seq: record.seq,
        });
        break;
      }
      case "question/answered": {
        const questionId = payload.question_id;
        if (typeof questionId === "string") questions.delete(questionId);
        break;
      }
      default:
        break;
    }
  }

  const lastApproval = [...approvals.values()].sort((a, b) => b.seq - a.seq)[0];
  if (lastApproval !== undefined) {
    return { phase: "approval", text: "等待你的审批", detail: lastApproval.name, seq: lastApproval.seq };
  }
  const lastQuestion = [...questions.values()].sort((a, b) => b.seq - a.seq)[0];
  if (lastQuestion !== undefined) {
    return {
      phase: "question",
      text: "等待你的回答",
      detail: firstLine(lastQuestion.question),
      seq: lastQuestion.seq,
    };
  }
  const lastRetry = [...retries.values()].sort((a, b) => b.seq - a.seq)[0];
  if (lastRetry !== undefined) {
    return {
      phase: "retry",
      text: `正在重试（第 ${lastRetry.attempt} 次）`,
      detail: null,
      seq: lastRetry.seq,
    };
  }
  const lastTool = [...tools.values()].sort((a, b) => b.seq - a.seq)[0];
  if (lastTool !== undefined) {
    const view = toolPhase(lastTool);
    return { phase: "tool", text: view.text, detail: view.detail, seq: lastTool.seq };
  }
  if (latestStep !== null) {
    const flags = steps.get(latestStep);
    if (flags !== undefined && !flags.responded) {
      if (flags.last === "reasoning") {
        return { phase: "thinking", text: "正在思考", detail: null, seq: flags.seq };
      }
      if (flags.last === "planning") {
        return { phase: "planning", text: "正在规划下一步", detail: null, seq: flags.seq };
      }
      if (flags.last === "text") {
        return { phase: "generating", text: "正在生成回答", detail: null, seq: flags.seq };
      }
      return { phase: "awaiting", text: "正在等待模型响应", detail: null, seq: flags.seq };
    }
  }
  return null;
}

/**
 * 底部状态条的会话级进度：第 N 轮 · 第 M 步（都从 1 起）。
 * 只数 `turn/start` 与 `step/start`，不掺相位词；还没开轮时返回 null。
 */
export function sessionProgress(records: readonly EventRecord[]): string | null {
  let turns = 0;
  let steps = 0;
  for (const record of records) {
    if (record.type === "turn/start") {
      turns += 1;
      steps = 0;
    } else if (record.type === "step/start") {
      steps += 1;
    }
  }
  if (turns === 0) return null;
  return `第 ${turns} 轮 · 第 ${Math.max(steps, 1)} 步`;
}

/** 等首 token 的附加提示：0–10s 无附加，10–30s 提示仍在等待，30s+ 提示检查端点。 */
export function waitHint(elapsedMs: number): string | null {
  if (elapsedMs >= 30_000) return "仍在等待，请检查端点与连接";
  if (elapsedMs >= 10_000) return "仍在等待模型响应…";
  return null;
}
