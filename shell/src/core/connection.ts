/** 连接状态纯转移：runtime 持有定时器与 AbortController，这里只算下一状态。 */

export type ConnectionStatus = "connecting" | "live" | "reconnecting" | "ended";

export interface ConnectionState {
  status: ConnectionStatus;
  /** 连续失败次数；成功打开一次即清零。 */
  failures: number;
  endReason: string | null;
  endCode: string | null;
}

export const initialConnection: ConnectionState = {
  status: "connecting",
  failures: 0,
  endReason: null,
  endCode: null,
};

export const MAX_BACKOFF_SECONDS = 30;

/** 指数退避：1, 2, 4, 8, 16, 30, 30…（`failures` 从 1 起算）。 */
export function backoffSeconds(failures: number): number {
  return Math.min(2 ** Math.max(failures - 1, 0), MAX_BACKOFF_SECONDS);
}

export function connectionLive(state: ConnectionState): ConnectionState {
  return { ...state, status: "live", failures: 0 };
}

export function connectionLost(state: ConnectionState): ConnectionState {
  return { ...state, status: "reconnecting", failures: state.failures + 1 };
}

/** `stream/end` 是终态：不自动重连，按 reason 呈现。 */
export function connectionEnded(
  state: ConnectionState,
  reason: string,
  code: string | null,
): ConnectionState {
  return { ...state, status: "ended", endReason: reason, endCode: code };
}
