import { z } from "zod";

import { stageSchema } from "./stage.js";

export const aiWritePolicySchema = z.enum(["manual_each", "auto_apply"]);

function isSupportedTimeZone(value: string): boolean {
  try {
    new Intl.DateTimeFormat("en-US", { timeZone: value });
    return true;
  } catch {
    return false;
  }
}

export const timeZoneSchema = z
  .string()
  .trim()
  .min(1)
  .refine(isSupportedTimeZone, "must be a valid IANA time zone");

export const timerModeSchema = z.enum(["countdown", "countup", "pomodoro"]);

export const activeTimerSchema = z.object({
  itemId: z.string().min(1),
  mode: timerModeSchema,
  startedAt: z.iso.datetime(),
  elapsedBeforePauseSeconds: z.number().int().nonnegative(),
  paused: z.boolean(),
});

export type TimerMode = z.infer<typeof timerModeSchema>;
export type ActiveTimer = z.infer<typeof activeTimerSchema>;

/**
 * Service-layer default daily capacity (005.1) for legacy workspaces without
 * the optional field — the single source of truth for the number. The web
 * client cannot runtime-import core (dual-import constraint: web lib modules
 * load under both root vitest NodeNext resolution and the Next bundle), so
 * web/app/lib/capacity.ts keeps a mirror copy; tests/web/capacity.test.ts
 * pins the two equal.
 */
export const DEFAULT_DAILY_CAPACITY_MINUTES = 480;

/**
 * 010.1: the week-start values are a named export so the service layer can
 * validate an untyped value that arrives from the HTTP boundary — the same
 * shape as `aiWritePolicySchema`. The enum's values and the workspace schema
 * are unchanged; only the inline literal became a named constant.
 */
export const weekStartSchema = z.enum(["monday", "sunday"]);

/**
 * 012.1: the team dimension's member. The three role values are STORED and
 * never CONSULTED — there is no login, no session, no auth middleware and no
 * cross-device sync, and nothing in the app behaves differently because of a
 * member's role.
 */
export const memberRoleSchema = z.enum(["admin", "member", "guest"]);

export const memberSchema = z.object({
  id: z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_-]*$/),
  name: z.string().trim().min(1),
  role: memberRoleSchema,
  agent: z.boolean().optional(),
});

/**
 * 012.1: a member id is unique within its workspace. The rule lives in the
 * SCHEMA, so every write path inherits it: a duplicate id fails the parse and
 * the write never lands. This is a DATA rule, not a permission rule.
 */
export const membersSchema = z.array(memberSchema).superRefine((members, ctx) => {
  const seen = new Set<string>();
  members.forEach((member, index) => {
    if (seen.has(member.id)) {
      ctx.addIssue({
        code: "custom",
        path: [index, "id"],
        message: `member id must be unique within its workspace: ${member.id}`,
      });
    }
    seen.add(member.id);
  });
});

export type MemberRole = z.infer<typeof memberRoleSchema>;
export type Member = z.infer<typeof memberSchema>;

export const workspaceSchema = z.object({
  schemaVersion: z.literal(1),
  id: z.string().min(1),
  name: z.string().min(1),
  defaultTimeZone: timeZoneSchema,
  weekStart: weekStartSchema,
  aiWritePolicy: aiWritePolicySchema,
  stages: z.array(stageSchema).optional(),
  // Absent on legacy workspaces; the service layer falls back to
  // DEFAULT_DAILY_CAPACITY_MINUTES.
  dailyCapacityMinutes: z.number().int().positive().optional(),
  // 012.1: the team dimension. Its ABSENCE means the dimension is off — the
  // default state for every workspace that never turned it on, and the state
  // a workspace returns to when its last member is removed. Same optional
  // field pattern as dailyCapacityMinutes: schemaVersion stays 1, and there
  // is no migration.
  members: membersSchema.optional(),
  activeTimer: activeTimerSchema.optional(),
  version: z.number().int().positive(),
  createdAt: z.iso.datetime(),
  updatedAt: z.iso.datetime(),
});

export type Workspace = z.infer<typeof workspaceSchema>;
