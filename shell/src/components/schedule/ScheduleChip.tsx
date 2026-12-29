import { formatScheduleCN, isReview, type ScheduleItem } from "../../runtime/schedule";
import { useScheduleStore } from "../../stores/schedule";
export const itemClass = (item: ScheduleItem): string => isReview(item) ? "border border-orange-400/60 bg-orange-900/20 text-orange-100" : item.kind === "milestone" ? "bg-amber-800/50 text-amber-50" : item.kind === "task" ? "bg-sky-900/60 text-sky-50" : "bg-neutral-700/60 text-fg";
export default function ScheduleChip({ item, className = "" }: { item: ScheduleItem; className?: string }) {
  const selected = useScheduleStore((state) => state.selectedId === item.id), selectItem = useScheduleStore((state) => state.selectItem), review = isReview(item);
  return <button type="button" data-testid={`schedule-item-${item.id}`} data-kind={review ? "review" : item.kind} data-selected={selected} title={`${item.title}（${formatScheduleCN(item.plainDate)}）`} onClick={() => selectItem(item.id)} className={`flex w-full min-w-0 items-center gap-1 rounded-md px-1.5 py-1 text-left text-11 leading-tight ${itemClass(item)} ${selected ? "ring-2 ring-sky-400" : ""} ${className}`}><span className="text-10">{item.kind === "milestone" ? "○" : review ? "✦" : "●"}</span><span className="truncate">{review ? `验收 · ${item.title}` : item.title}</span></button>;
}
