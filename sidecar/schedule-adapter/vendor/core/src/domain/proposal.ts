import { z } from "zod";

import { itemSchema } from "./item.js";

export const proposalOperationSchema = z.object({
  id: z.string().uuid(),
  type: z.literal("put_item"),
  state: z.enum(["pending", "applied", "rejected"]),
  baseVersion: z.number().int().positive().nullable(),
  record: itemSchema,
});

export const proposalSchema = z.object({
  schemaVersion: z.literal(1),
  id: z.string().uuid(),
  actor: z.literal("ai"),
  state: z.enum(["pending", "partially_applied", "applied", "rejected"]),
  operations: z.array(proposalOperationSchema).min(1),
  createdAt: z.iso.datetime(),
  updatedAt: z.iso.datetime(),
});

export type Proposal = z.infer<typeof proposalSchema>;
