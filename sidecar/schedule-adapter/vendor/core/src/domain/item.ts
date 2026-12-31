import { z } from "zod";

import { isWallClockEnd, isWallClockStart } from "../wall-clock.js";
import { isTimelineRank } from "../timeline-rank.js";

const recordIdSchema = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);

// Local wall-clock `HH:mm`, interpreted against `plainDate`; no timezone math.
// `24:00` is accepted as the exclusive day boundary — only valid as `endsAt`
// (enforced in validateTimeRange); `startsAt` must be a regular HH:mm.
const wallClockTimeSchema = z
  .string()
  .refine(isWallClockEnd, "must be a local HH:mm time");

/** Minutes since 00:00; `24:00` is the day boundary (1440). */
function wallClockMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(":").map(Number);
  return h! * 60 + m!;
}

interface TimeRangeFields {
  kind: string;
  plainDate?: string | undefined;
  startsAt?: string | undefined;
  endsAt?: string | undefined;
  endsDate?: string | undefined;
}

function validateTimeRange(value: TimeRangeFields, ctx: z.RefinementCtx): void {
  const { startsAt, endsAt } = value;
  if ((startsAt === undefined) !== (endsAt === undefined)) {
    ctx.addIssue({
      code: "custom",
      message: "startsAt and endsAt must appear together",
    });
    return;
  }
  if (startsAt === undefined || endsAt === undefined) {
    return;
  }
  // 007.1 timed multi-day span: a task/milestone with endsDate after
  // plainDate may carry startsAt (first-day start) and endsAt (last-day
  // end); the same-day ordering rule does not apply across days.
  const isTimedSpan =
    value.endsDate !== undefined &&
    value.plainDate !== undefined &&
    value.endsDate > value.plainDate;
  if (value.kind !== "time_block" && !isTimedSpan) {
    ctx.addIssue({
      code: "custom",
      message: "only time_block items may carry startsAt/endsAt",
    });
    return;
  }
  if (!isWallClockStart(startsAt)) {
    ctx.addIssue({
      code: "custom",
      message: "startsAt must be a regular HH:mm time (24:00 is end-only)",
    });
    return;
  }
  if (!isTimedSpan && wallClockMinutes(endsAt) <= wallClockMinutes(startsAt)) {
    ctx.addIssue({
      code: "custom",
      message: "endsAt must be after startsAt (same day)",
    });
  }
}

interface EndsDateFields {
  kind: string;
  plainDate?: string | undefined;
  endsDate?: string | undefined;
}

// 007.1 multi-day spans: endsDate is the optional span end (ISO date), carried
// by task/milestone only. It requires plainDate and must not precede it;
// endsDate == plainDate is a legal single-day value, kept as-is.
function validateEndsDate(value: EndsDateFields, ctx: z.RefinementCtx): void {
  const { endsDate, plainDate } = value;
  if (endsDate === undefined) {
    return;
  }
  if (value.kind === "time_block") {
    ctx.addIssue({
      code: "custom",
      message: "time_block items may not carry endsDate",
    });
    return;
  }
  if (plainDate === undefined) {
    ctx.addIssue({
      code: "custom",
      message: "endsDate requires plainDate",
    });
    return;
  }
  if (endsDate < plainDate) {
    ctx.addIssue({
      code: "custom",
      message: "endsDate must not be before plainDate",
    });
  }
}

const itemBaseSchema = z.object({
  id: recordIdSchema,
  projectId: recordIdSchema.nullable().optional(),
  title: z.string().trim().min(1),
  kind: z.enum(["milestone", "task", "time_block"]),
  plainDate: z.iso.date().optional(),
  startsAt: wallClockTimeSchema.optional(),
  endsAt: wallClockTimeSchema.optional(),
  stageId: recordIdSchema.optional(),
  status: z.enum(["planned", "in_progress", "done"]).optional(),
  // Whole minutes credited by focus sessions; absent on legacy items.
  actualMinutes: z.number().int().nonnegative().optional(),
  // Human-set estimate (006.3); absent on legacy items. Same optional-field
  // pattern as actualMinutes — schemaVersion stays 1.
  estimatedMinutes: z.number().int().nonnegative().optional(),
  // Optional span end (007.1); task/milestone only. Same optional-field
  // pattern as estimatedMinutes — schemaVersion stays 1.
  endsDate: z.iso.date().optional(),
  // 011.4: the timeline's user-controlled ROW RANK — the visible week's first
  // day and the row's position inside it ("2026-11-16#3"). One optional field,
  // same optional-field pattern as actualMinutes / estimatedMinutes /
  // endsDate: schemaVersion stays 1, there is no migration, and an old
  // workspace opens with exactly today's behavior (no field, derived order).
  // The value is a COMPOSITE — the week AND the position — because the item's
  // own plainDate does not stand in for the rank's week: an item that changes
  // week by another route comes back un-ranked in its new week.
  timelineRank: z.string().refine(isTimelineRank, "must be a timeline rank").optional(),
  // 012.1: the item's ASSIGNEE — an optional reference to a member's id in
  // the workspace's `members` array. ABSENT means unassigned. Same
  // optional-field pattern as actualMinutes / estimatedMinutes / endsDate /
  // timelineRank: schemaVersion stays 1, there is no migration, and an item
  // without it renders exactly as it did before. Whether the reference
  // RESOLVES to a member is the service layer's rule — this schema has no
  // workspace to resolve it against.
  assigneeId: z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_-]*$/).optional(),
  refTaskId: recordIdSchema.optional(),
});

export const itemInputSchema = itemBaseSchema
  .superRefine(validateTimeRange)
  .superRefine(validateEndsDate);

export const itemSchema = itemBaseSchema
  .extend({
    schemaVersion: z.literal(1),
    projectId: recordIdSchema.nullable(),
    status: z.enum(["planned", "in_progress", "done"]),
    version: z.number().int().positive(),
    createdAt: z.iso.datetime(),
    updatedAt: z.iso.datetime(),
  })
  .superRefine(validateTimeRange)
  .superRefine(validateEndsDate);

export type ItemInput = z.infer<typeof itemInputSchema>;
export type ScheduleItem = z.infer<typeof itemSchema>;
