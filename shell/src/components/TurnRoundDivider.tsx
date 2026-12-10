interface TurnRoundDividerProps {
  round: number;
  cap: number | null;
}

/** 目标轮次分隔线：`[轮 n/cap]`，不冒充用户气泡。 */
export default function TurnRoundDivider({ round, cap }: TurnRoundDividerProps) {
  return (
    <div
      data-testid="turn-round-divider"
      data-round={round}
      className="border-t border-neutral-800 pt-2 text-xs text-neutral-500"
    >
      [{cap === null ? `轮 ${round}` : `轮 ${round}/${cap}`}]
    </div>
  );
}
