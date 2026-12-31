import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@schedule-workbench/core": new URL("./vendor/core/src/index.ts", import.meta.url).pathname } },
});
