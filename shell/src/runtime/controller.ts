import { requestJson } from "./http";
import type {
  CreateSessionBody,
  CreateSessionResponse,
  SendMessageResponse,
  SessionEntry,
  SessionList,
} from "./types";

export async function listSessions(): Promise<SessionEntry[]> {
  const body = await requestJson<SessionList>("/sessions");
  return body.sessions;
}

export function requestCreateSession(body: CreateSessionBody): Promise<CreateSessionResponse> {
  return requestJson<CreateSessionResponse>("/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function requestDeleteSession(sessionId: string): Promise<SessionEntry> {
  return requestJson<SessionEntry>(`/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

export function requestSendMessage(
  sessionId: string,
  content: string,
): Promise<SendMessageResponse> {
  return requestJson<SendMessageResponse>(
    `/sessions/${encodeURIComponent(sessionId)}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    },
  );
}

/** 列表轮询是副作用：只在页面可见时跑，返回停止函数。 */
export function watchSessions(run: () => void, intervalMs = 5000): () => void {
  const timer = window.setInterval(() => {
    if (!document.hidden) run();
  }, intervalMs);
  return () => window.clearInterval(timer);
}
