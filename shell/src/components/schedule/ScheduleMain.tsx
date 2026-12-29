import { useState, type FormEvent } from "react";
import { useAppStore } from "../../stores/app";
import { useScheduleStore } from "../../stores/schedule";
import Icon from "../icons";
import IconButton from "../IconButton";
import ScheduleChatList, { type ScheduleChatAction, type ScheduleChatMessage } from "./ScheduleChatList";

const SUGGESTIONS = ["看看我今天有什么安排", "帮我把待验收任务排进日历", "新建明天下午3点的复盘会，45分钟"];
const INITIAL_MESSAGES: ScheduleChatMessage[] = [{ role: "assistant", text: "告诉我安排就行，改完右侧日程窗口同步更新。" }];
const CONTEXTS = ["个人日程上下文", "待确认日程", "团队项目"] as const;
const MODELS = ["deepseek-v4.1-flash", "deepseek-v4.1"] as const;

interface Props {
  sidebarCollapsed?: boolean;
  onExpandSidebar?: () => void;
}

export default function ScheduleMain({ sidebarCollapsed = false, onExpandSidebar }: Props) {
  const railOpen = useAppStore((state) => state.rightRailOpen);
  const toggleRail = useAppStore((state) => state.toggleRightRail);
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<ScheduleChatMessage[]>(INITIAL_MESSAGES);
  const [context, setContext] = useState<string>(CONTEXTS[0]);
  const [model, setModel] = useState<string>(MODELS[0]);
  const [menu, setMenu] = useState<"context" | "model" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const handleAction = (action: ScheduleChatAction) => {
    if (action.type !== "undo") return;
    const state = useScheduleStore.getState();
    if (state.undoStack.length > 0) { void state.undo(); return; }
    setMessages((current) => (current.length > 1 ? current.slice(0, -2) : current));
    setNotice("已撤销上一步（本地演示）");
  };
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const text = draft.trim();
    if (text === "") return;
    setMessages((current) => [...current, { role: "user", text }, { role: "assistant", text: `已把「${text}」加入日程（S9a 本地演示，S9b 接入真实后端）。`, ok: true, actions: [{ type: "undo", label: "撤销上一步" }] }]);
    setDraft("");
  };
  return (
    <div data-testid="schedule-main" className="flex min-h-0 flex-1 flex-col">
      <header data-testid="schedule-assistant-header" className="flex h-[52px] flex-none items-center gap-3 border-b border-line px-5">
        {sidebarCollapsed && onExpandSidebar !== undefined ? (
          <IconButton testId="sidebar-expand" label="展开侧栏" icon="panel-left" className="sidebar-expand-btn" onClick={onExpandSidebar} />
        ) : null}
        <span className="text-sm font-semibold text-fg">日程助手</span>
        <div className="ml-auto flex items-center gap-2"><IconButton testId="schedule-rail-toggle" label={railOpen ? "收起右侧窗口" : "在右侧打开日程窗口"} icon="panel-right" expanded={railOpen} onClick={() => toggleRail()} /></div>
      </header>
      <div className="canvas" data-testid="schedule-chat">
        <ScheduleChatList messages={messages} suggestions={SUGGESTIONS} onSuggestion={setDraft} onAction={handleAction} />
      </div>
      <div className="composer-dock"><div className="composer-inner">
        <form className="composer-card gap-2 p-2" onSubmit={submit}>
          <textarea data-testid="schedule-composer" className="composer-input min-h-9" rows={2} value={draft} placeholder="例如：新建明天下午3点的评审会；把复盘改到周六上午；帮我把待验收排进日历…" aria-label="给日程助手发消息" onChange={(event) => setDraft(event.target.value)} />
          <div className="composer-tools" data-testid="schedule-composer-tools">
            <div className="tools-left">
              <div className="relative">
                <button type="button" className="tool-btn" data-testid="schedule-context-add" title="带入上下文" aria-label="带入上下文" aria-haspopup="menu" aria-expanded={menu === "context"} onClick={() => setMenu((current) => (current === "context" ? null : "context"))}><Icon name="plus" size={16} /></button>
                {menu === "context" ? <div data-testid="schedule-context-menu" role="menu" className="absolute bottom-full left-0 z-30 mb-1 w-44 rounded-lg border border-line-strong bg-surface-raised p-1 shadow-float">
                  <p className="px-2 py-1 text-10 text-fg-muted">带入上下文</p>
                  {CONTEXTS.map((item) => <button key={item} type="button" role="menuitem" data-testid={`schedule-context-option-${item}`} className="block w-full rounded px-2 py-1.5 text-left text-11 hover:bg-surface-hover" onClick={() => { setContext(item); setMenu(null); setNotice(`已带入「${item}」`); }}>{item}</button>)}
                </div> : null}
              </div>
              <span className="chip" data-testid="schedule-context-chip">{context}</span>
            </div>
            <div className="tools-right">
              <div className="relative">
                <button type="button" className="chip" data-testid="schedule-model-chip" aria-haspopup="menu" aria-expanded={menu === "model"} onClick={() => setMenu((current) => (current === "model" ? null : "model"))}><Icon name="model" size={14} />{model}</button>
                {menu === "model" ? <div data-testid="schedule-model-menu" role="menu" className="absolute bottom-full right-0 z-30 mb-1 w-48 rounded-lg border border-line-strong bg-surface-raised p-1 shadow-float">
                  <p className="px-2 py-1 text-10 text-fg-muted">模型（S9a 占位）</p>
                  {MODELS.map((item) => <button key={item} type="button" role="menuitem" data-testid={`schedule-model-option-${item}`} className="block w-full rounded px-2 py-1.5 text-left text-11 hover:bg-surface-hover" onClick={() => { setModel(item); setMenu(null); setNotice(`已选择模型「${item}」`); }}>{item}</button>)}
                </div> : null}
              </div>
              <button type="submit" className="send" data-testid="schedule-send" aria-label="发送" disabled={draft.trim() === ""}><Icon name="send" size={16} /></button>
            </div>
          </div>
          {notice === null ? null : <p data-testid="schedule-composer-notice" role="status" className="px-1 text-10 text-fg-muted">{notice}</p>}
        </form>
      </div></div>
    </div>
  );
}
