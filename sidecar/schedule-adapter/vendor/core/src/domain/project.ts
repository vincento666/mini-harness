import { z } from "zod";

const recordIdSchema = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_-]*$/);

export const projectColorTokenSchema = z.enum([
  "blue",
  "green",
  "purple",
  "orange",
  "pink",
  "teal",
]);

export const projectSchema = z.object({
  schemaVersion: z.literal(1),
  id: recordIdSchema,
  title: z.string().trim().min(1),
  colorToken: projectColorTokenSchema,
  version: z.number().int().positive(),
  createdAt: z.iso.datetime(),
  updatedAt: z.iso.datetime(),
});

export type ProjectColorToken = z.infer<typeof projectColorTokenSchema>;
export type Project = z.infer<typeof projectSchema>;
