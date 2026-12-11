import { useMemo } from "react";
import type { EventRecord } from "../core/events";
import { stepSpeeds } from "../core/metering";
import { trajectory, type TrajectoryRole, type TrajectoryRow } from "../core/trajectory";

interface Props {
  records: readonly EventRecord[];
  onSelectTool: (callId: string) => void;
}

const ROLE_CLASS: Record<TrajectoryRole, string> = {
  SYSTEM: "border-neutral-700 bg-neutral-900 text-neutral-400",
  CONTEXT: "border-sky-900 bg-sky-950/30 text-sky-300",
  USER: "border-neutral-800 bg-neutral-900 text-neutral-200",
  ASSISTANT: "border-neutral-800 bg-neutral-800/50 text-neutral-100",
  TOOL: "border-amber-900 bg-amber-950/20 text-amber-300",
};

function Row({ row, onSelectTool }: { row: TrajectoryRow; onSelectTool: (callId: string) => void }) {
  const body = (
    <>
      <span data-testid="trajectory-role" className="shrink-0 text-[10px] font-medium uppercase">
        {row.role}
      </span>
      <span className="min-w-0 flex-1">
        {row.type === "tool/call" ? (
          <span className="block">
            <span className="font-medium">{row.text}</span>
            {row.args === null ? null : (
              <code data-testid="trajectory-tool-args" className="block truncate text-neutral-500">
                {row.args}
              </code>
            )}
            {row.result === null ? null : (
              <span data-testid="trajectory-tool-result" className="block truncate text-neutral-500">
                {row.result}
              </span>
            )}
          </span>
        ) : (
          <span className="block truncate">{row.text}</span>
        )}
      </span>
    </>
  );

  if (row.type === "tool/call" && row.toolCallId !== null) {
    return (
      <button
        type="button"
        data-testid="trajectory-tool"
        data-call-id={row.toolCallId}
        data-role={row.role}
        className={`flex w-full items-start gap-2 rounded border px-2 py-1 text-left text-xs ${ROLE_CLASS[row.role]}`}
        onClick={() => onSelectTool(row.toolCallId as string)}
      >
        {body}
      </button>
    );
  }

  return (
    <div
      data-testid="trajectory-row"
      data-role={row.role}
      data-seq={row.seq}
      className={`flex items-start gap-2 rounded border px-2 py-1 text-xs ${ROLE_CLASS[row.role]}`}
    >
      {body}
    </div>
  );
}

export default function TrajectoryView({ records, onSelectTool }: Props) {
  const data = useMemo(() => trajectory(records), [records]);
  const speeds = useMemo(() => stepSpeeds(records), [records]);

  return (
    <div data-testid="trajectory-view" className="space-y-2">
      <div data-testid="trajectory-chips" className="flex flex-wrap gap-x-3 text-xs text-neutral-500">
        <span data-testid="chip-duration">
          总时长 {data.chips.durationS === null ? "—" : `${data.chips.durationS}s`}
        </span>
        <span data-testid="chip-turns">轮数 {data.chips.turns}</span>
        <span data-testid="chip-steps">步数 {data.chips.steps}</span>
        <span data-testid="chip-tools">工具调用 {data.chips.toolCalls}</span>
      </div>

      {data.preamble.length === 0 ? null : (
        <div data-testid="trajectory-preamble" className="space-y-1">
          {data.preamble.map((row) => (
            <Row key={`preamble-${row.seq}`} row={row} onSelectTool={onSelectTool} />
          ))}
        </div>
      )}

      {data.turns.map((turn) => (
        <section
          key={`turn-${turn.turn}`}
          data-testid="trajectory-turn"
          data-turn={turn.turn}
          className="space-y-1 border-t border-neutral-800 pt-2"
        >
          <h3 className="text-xs text-neutral-400">
            轮 {turn.turn}
            {turn.durationS === null ? null : ` · ${turn.durationS}s`}
            {` · ${turn.steps.length} 步 · ${turn.toolCalls} 次工具调用`}
          </h3>
          {turn.rows.map((row) => (
            <Row key={`turn-${turn.turn}-row-${row.seq}`} row={row} onSelectTool={onSelectTool} />
          ))}
          {turn.steps.map((step) => {
            const speed = speeds.get(step.stepId);
            return (
              <section
                key={`step-${turn.turn}-${step.stepId}`}
                data-testid="trajectory-step"
                data-step-id={step.stepId}
                className="space-y-1 pl-2"
              >
                <h4 className="text-xs text-neutral-500">
                  步 {step.stepId}
                  {speed === undefined ? null : speed.running ? (
                    <span data-testid="step-speed"> · …</span>
                  ) : speed.tokensPerSecond === null ? null : (
                    <span data-testid="step-speed"> · {speed.tokensPerSecond} tok/s</span>
                  )}
                </h4>
                {step.rows.map((row) => (
                  <Row
                    key={`step-${step.stepId}-row-${row.seq}`}
                    row={row}
                    onSelectTool={onSelectTool}
                  />
                ))}
              </section>
            );
          })}
        </section>
      ))}
    </div>
  );
}
