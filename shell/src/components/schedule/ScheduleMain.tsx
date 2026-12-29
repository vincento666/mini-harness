import { useState } from "react";
import { useAppStore } from "../../stores/app";
import { useScheduleStore } from "../../stores/schedule";
import Icon from "../icons";
import IconButton from "../IconButton";
import ScheduleChatList, { type ScheduleChatAction, type ScheduleChatMessage } from "./ScheduleChatList";

const SUGGESTIONS = ["看看我今天有什么安排", "帮我把待验收任务排进日历", "新建明天下午3点的复盘会，45分钟"];
const INITIAL_MESSAGES: ScheduleChatMessage[] = [{ role: "assistant", text: "告诉我安排就行，改完右侧日程窗口同步更新。" }];

export default function ScheduleMain() {
  const railOpen = useAppStore((state) => state.rightRailOpen);
  const toggleRail = useAppStore((state) => state.toggleRightRail);
  const [draft, setDraft] = useState("");
  const handleAction = (action: ScheduleChatAction) => { if (action.type === "undo") void useScheduleStore.getState().undo(); };
  return (
    <div data-testid="schedule-main" className="flex min-h-0 flex-1 flex-col">
      <header data-testid="schedule-assistant-header" className="flex h-[52px] flex-none items-center gap-3 border-b border-line px-5">
        <span className="text-sm font-semibold text-fg">日程助手</span>
        <div className="ml-auto flex items-center gap-2"><IconButton testId="schedule-rail-toggle" label={railOpen ? "收起右侧窗口" : "在右侧打开日程窗口"} icon="panel-right" expanded={railOpen} onClick={() => toggleRail()} /></div>
      </header>
      <div className="canvas" data-testid="schedule-chat">
        <ScheduleChatList messages={INITIAL_MESSAGES} suggestions={SUGGESTIONS} onSuggestion={setDraft} onAction={handleAction} />
      </div>
      <div className="composer-dock"><div className="composer-inner">
        <form className="composer-card gap-2 p-2" onSubmit={(event) => event.preventDefault()}>
          <textarea data-testid="schedule-composer" className="composer-input min-h-9" rows={2} value={draft} placeholder="例如：新建明天下午3点的评审会；把复盘改到周六上午；帮我把待验收排进日历…" aria-label="给日程助手发消息" onChange={(event) => setDraft(event.target.value)} />
          <div className="composer-tools" data-testid="schedule-composer-tools">
            <div className="tools-left">
              <button type="button" className="tool-btn" data-testid="schedule-context-add" title="添加上下文" aria-label="添加上下文"><Icon name="plus" size={16} /></button>
              <span className="chip" data-testid="schedule-context-chip">个人日程上下文</span>
            </div>
            <div className="tools-right">
              <span className="chip" data-testid="schedule-model-chip"><Icon name="model" size={14} />deepseek-v4.1-flash</span>
              <button type="submit" className="send" data-testid="schedule-send" aria-label="发送" disabled={draft.trim() === ""}><Icon name="send" size={16} /></button>
            </div>
          </div>
        </form>
      </div></div>
    </div>
  );
}
