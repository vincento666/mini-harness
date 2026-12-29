export interface ScheduleChatAction { type: string; label: string; }
export interface ScheduleChatMessage { role: "user" | "assistant"; text: string; ok?: boolean; actions?: readonly ScheduleChatAction[]; }

interface Props {
  messages: readonly ScheduleChatMessage[];
  suggestions: readonly string[];
  onSuggestion: (text: string) => void;
  onAction?: (action: ScheduleChatAction) => void;
}

export default function ScheduleChatList({ messages, suggestions, onSuggestion, onAction }: Props) {
  return (
    <div data-testid="schedule-chat-list" className="canvas-inner flex flex-col gap-3 pt-6">
      {messages.map((message, index) => message.role === "user"
        ? <div key={index} data-testid="schedule-msg-user" className="msg-row user"><div className="bubble">{message.text}</div></div>
        : <div key={index} data-testid="schedule-msg-assistant" className="msg-row assistant"><div className="msg-body">
            <p className="text-13 leading-6 text-fg-secondary">{message.text}</p>
            {message.ok ? <div data-testid="schedule-msg-synced" className="mt-1.5 text-10" style={{ color: "rgb(var(--success))" }}>✓ 已同步日程</div> : null}
            {message.actions && message.actions.length > 0 ? <div className="mt-2 flex flex-wrap gap-1.5">{message.actions.map((action) => <button key={action.type} type="button" data-testid={`schedule-msg-action-${action.type}`} className="btn ghost sm" onClick={() => onAction?.(action)}>{action.label}</button>)}</div> : null}
          </div></div>)}
      {suggestions.length > 0 ? <div data-testid="schedule-suggestions" className="flex flex-wrap gap-1.5">{suggestions.map((text) => <button key={text} type="button" data-testid="schedule-suggestion" className="rounded-lg border border-line-strong bg-surface-raised px-2.5 py-1 text-11 text-fg-secondary hover:text-fg" onClick={() => onSuggestion(text)}>{text}</button>)}</div> : null}
    </div>
  );
}
