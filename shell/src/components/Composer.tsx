import { useState } from "react";
import { useAppStore } from "../stores/app";

export default function Composer() {
  const currentSessionId = useAppStore((state) => state.currentSessionId);
  const sessions = useAppStore((state) => state.sessions);
  const sendMessage = useAppStore((state) => state.sendMessage);
  const composerError = useAppStore((state) => state.composerError);
  const [value, setValue] = useState("");

  const ended =
    sessions.find((session) => session.session_id === currentSessionId)?.status === "ended";

  async function submit() {
    const text = value.trim();
    if (text === "" || ended) return;
    const result = await sendMessage(text);
    if (result === "sent" || result === "queued") setValue("");
  }

  return (
    <div className="border-t border-neutral-800 p-3">
      {ended ? (
        <p data-testid="composer-ended" className="pb-2 text-xs text-neutral-500">
          会话已结束（只读）
        </p>
      ) : null}
      {composerError !== null ? (
        <p data-testid="composer-error" className="pb-2 text-xs text-red-400">
          {composerError}
        </p>
      ) : null}
      <div className="flex items-end gap-2">
        <textarea
          data-testid="composer-input"
          rows={3}
          value={value}
          disabled={ended}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void submit();
            }
          }}
          className="flex-1 resize-none rounded border border-neutral-700 bg-neutral-950 px-3 py-2 text-sm outline-none focus:border-neutral-500 disabled:opacity-40"
          placeholder={
            ended ? "会话已结束（只读）" : "输入消息，Enter 发送，Shift+Enter 换行"
          }
        />
        <button
          data-testid="composer-send"
          type="button"
          disabled={ended || value.trim() === ""}
          onClick={() => void submit()}
          className="rounded bg-neutral-100 px-3 py-2 text-sm font-medium text-neutral-900 disabled:opacity-40"
        >
          发送
        </button>
      </div>
    </div>
  );
}
