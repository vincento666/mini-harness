import { expect, test } from "vitest";
import { itemSchema, workspaceSchema } from "@schedule-workbench/core";

test("003.1 core package exports domain schemas", () => {
  expect(itemSchema).toBeDefined();
  expect(workspaceSchema).toBeDefined();
});
