import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@schedule-workbench/core": new URL("./vendor/core/src/index.ts", import.meta.url).pathname } },
  // dist/ 是 tsc 产物：其中的 *.test.js 会被默认 include 命中，构建后门禁会多跑一遍并误红。
  test: { exclude: ["**/node_modules/**", "**/dist/**"] },
});
