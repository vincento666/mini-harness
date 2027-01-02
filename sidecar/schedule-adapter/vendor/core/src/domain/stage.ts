import { z } from "zod";

import { projectColorTokenSchema } from "./project.js";

const recordIdSchema = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);

export const stageColorTokenSchema = z.enum([
  ...projectColorTokenSchema.options,
  "red",
  "yellow",
]);

export const stageSchema = z.object({
  id: recordIdSchema,
  title: z.string().trim().min(1),
  colorToken: stageColorTokenSchema,
  // 013.2: the column's WIP limit — ONE optional positive integer. ABSENT
  // means "no limit", and a stage without it renders exactly as 012.1 and
  // 013.1 rendered. Same optional-field pattern as `actualMinutes`,
  // `estimatedMinutes`, `endsDate`, `timelineRank`, `assigneeId` and
  // `members`: `schemaVersion` stays 1 and there is no migration. The field is
  // a LIMIT on a column, never a permission or an enforcement — the board
  // emphasises an over-limit column and hides nothing.
  wipLimit: z.number().int().positive().optional(),
});

export type StageColorToken = z.infer<typeof stageColorTokenSchema>;
export type Stage = z.infer<typeof stageSchema>;

/** Palette order for pickers — derived from the schema so they never drift. */
export const stageColorTokens: StageColorToken[] = [...stageColorTokenSchema.options];

/**
 * 012.1: the four default stages land as ordinary rows in the EXISTING
 * workspace-level stage array — no new stage template field. Their ids are
 * FIXED, so a stage the human renamed or recoloured is still recognisable as
 * one of the defaults, and a default the human deleted is recognisable too.
 */
export const DEFAULT_STAGE_IDS = ["todo", "doing", "review", "done"] as const;

export const DEFAULT_STAGES: readonly Stage[] = [
  { id: "todo", title: "待办", colorToken: "blue" },
  { id: "doing", title: "进行中", colorToken: "green" },
  { id: "review", title: "待评审", colorToken: "purple" },
  { id: "done", title: "完成", colorToken: "teal" },
];

/**
 * 012.1: the seed is IDEMPOTENT and write-once. It writes NOTHING unless the
 * workspace's stage list carries NONE of the four default ids, so a stage the
 * human renamed, recoloured or reordered keeps its own values, and a default
 * the human deleted is never resurrected while any of the four default ids
 * survives.
 *
 * NOT COVERED — the post-acceptance waiver of 2026-12-10: when the human
 * deletes ALL FOUR default stages, turns the team dimension off and turns it
 * on again, this function writes the four defaults again. That path is
 * WAIVED, not met.
 */
export function seedDefaultStages(stages: Stage[]): Stage[] {
  const carriesADefault = stages.some((stage) =>
    (DEFAULT_STAGE_IDS as readonly string[]).includes(stage.id),
  );
  if (carriesADefault) {
    return stages;
  }
  return [...stages, ...DEFAULT_STAGES];
}
