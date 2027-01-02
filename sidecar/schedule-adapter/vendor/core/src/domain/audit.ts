import { z } from "zod";

import { itemSchema } from "./item.js";

export const auditEventSchema = z.object({
  schemaVersion: z.literal(1),
  id: z.string().uuid(),
  actor: z.enum(["human", "ai"]),
  action: z.literal("put_item"),
  policy: z.enum(["human_direct", "manual_each", "auto_apply"]),
  before: itemSchema.nullable(),
  after: itemSchema,
  createdAt: z.iso.datetime(),
});

export type AuditEvent = z.infer<typeof auditEventSchema>;
