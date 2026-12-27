import { inScheduleScope, isReview } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
export default function Inbox({ onClose }: { onClose: () => void }) {
  const { items, scope, pendingProposals, selectedId, selectItem, decide } = useScheduleStore();
  const inbox = items.filter((item) => inScheduleScope(item, scope) && !item.plainDate && item.kind !== "milestone");
  const pending = pendingProposals.flatMap((proposal) => (proposal.operations ?? []).filter((operation) => operation.state === "pending").map((operation) => ({ proposalId: proposal.id, operation })));
  return (
    <div data-testid="schedule-inbox-pop" className="absolute left-2.5 top-11 z-20 max-h-[70%] w-64 overflow-auto rounded-xl border border-line-strong bg-surface-raised p-2 shadow-float">
      <div className="flex items-center px-1 pb-2 text-xs font-semibold text-fg">收件箱 ({inbox.length})<button type="button" data-testid="schedule-inbox-close" aria-label="关闭收件箱" className="ml-auto text-fg-muted hover:text-fg" onClick={onClose}>×</button></div>
      <div className="flex flex-col gap-1.5">{inbox.map((item) => <button key={item.id} type="button" data-testid={`inbox-item-${item.id}`} data-selected={selectedId === item.id} onClick={() => selectItem(item.id)} className={`rounded-lg border border-line bg-surface p-2 text-left ${selectedId === item.id ? "ring-2 ring-sky-400" : ""}`}><div className="truncate text-xs font-medium text-fg">{isReview(item) ? "✦ " : ""}{item.title}</div><div className="mt-1 text-11 text-fg-muted">{item.estimatedMinutes ?? 0}m · 待排期</div></button>)}{inbox.length === 0 ? <div className="px-1 py-2 text-11 text-fg-muted">收件箱已清空</div> : null}</div>
      {pending.length === 0 ? null : <div className="mt-2 border-t border-line pt-2">
        <div className="px-1 pb-1.5 text-11 font-semibold text-fg-secondary">待确认</div>
        <div className="flex flex-col gap-1.5">{pending.map(({ proposalId, operation }) => <div key={operation.id} data-testid={`pending-${operation.id}`} className="rounded-lg border border-line bg-surface p-2"><div className="truncate text-xs font-medium text-fg">{isReview(operation.record) ? "✦ " : ""}{operation.record.title}</div><div className="mt-1 flex gap-2"><button type="button" data-testid={`pending-approve-${operation.id}`} className="btn primary sm" onClick={() => void decide(proposalId, operation.id, "approve")}>批准</button><button type="button" data-testid={`pending-reject-${operation.id}`} className="btn ghost sm" onClick={() => void decide(proposalId, operation.id, "reject")}>拒绝</button></div></div>)}</div>
      </div>}
    </div>
  );
}
