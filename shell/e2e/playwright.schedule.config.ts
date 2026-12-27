import { defineConfig, devices } from "@playwright/test";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

// 独立日程融合验收：端口/数据根与默认 19411/19421、P1.5 19412/19422、resume 19413/19423
// 及开发 workbench 3210/3211 全部错开；workbench root 固定在 shell/.e2e-schedule/workbench-root。
const HOST_PORT = 19442;
const WEB_PORT = 19452;
const WORKBENCH_PORT = 19451;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const SCHEDULE_TODAY = "2026-12-25";
const SHELL_DIR = fileURLToPath(new URL("..", import.meta.url));
const WORKBENCH_ROOT = fileURLToPath(new URL("../.e2e-schedule/workbench-root", import.meta.url));
// 真实 workbench 检出位置：优先 SCHEDULE_WORKBENCH_DIR，其次 mini-harness 的同级/上级兄弟目录。
const WORKBENCH_DIR =
  process.env.SCHEDULE_WORKBENCH_DIR ??
  [resolve(SHELL_DIR, "../schedule-workbench"), resolve(SHELL_DIR, "../../schedule-workbench")].find(
    (candidate) => existsSync(resolve(candidate, "package.json")),
  ) ??
  resolve(SHELL_DIR, "../schedule-workbench");

process.env.SCHEDULE_FUSION_SUITE = "1";

export default defineConfig({
  testDir: ".",
  testMatch: /schedule-fusion\.spec\.ts/,
  outputDir: "../test-results/schedule-fusion",
  timeout: 120_000,
  fullyParallel: false,
  workers: 1, // workbench revision / SSE 事件总线按串行语义使用
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    ...devices["Desktop Chrome"],
    viewport: { width: 1440, height: 900 },
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { viewport: { width: 1440, height: 900 } } }],
  webServer: [
    {
      cwd: SHELL_DIR,
      command:
        `cd "${WORKBENCH_DIR}" && NEXT_TELEMETRY_DISABLED=1 pnpm --filter @schedule-workbench/core run build && ` +
        `SCHEDULE_WORKBENCH_ROOT="${WORKBENCH_ROOT}" SCHEDULE_WORKBENCH_TODAY=${SCHEDULE_TODAY} ` +
        `NEXT_TELEMETRY_DISABLED=1 pnpm --filter @schedule-workbench/web exec next dev -p ${WORKBENCH_PORT}`,
      url: `http://127.0.0.1:${WORKBENCH_PORT}/api/state`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
    {
      cwd: SHELL_DIR,
      command:
        `rm -rf .e2e-schedule/ws-default .e2e-schedule/sessions && mkdir -p .e2e-schedule/ws-default .e2e-schedule/sessions && ` +
        `cp e2e/fixtures/0123456789abcdef0123456789abcdef.jsonl .e2e-schedule/sessions/0123456789abcdef0123456789abcdef.jsonl && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `MINIHNS_SCHEDULE_URL=http://127.0.0.1:${WORKBENCH_PORT} ` +
        `UV_FROZEN=1 uv run --project .. minihns host --http --port ${HOST_PORT} --fixture e2e/fixtures/turns.json ` +
        `--allow-auto-approval --workspace .e2e-schedule/ws-default --session-dir .e2e-schedule/sessions`,
      url: `http://127.0.0.1:${HOST_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      cwd: SHELL_DIR,
      command:
        `npm run build && MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_WEB_TOKEN=${WEB_TOKEN} ` +
        `MINIHNS_SCHEDULE_URL=http://127.0.0.1:${WORKBENCH_PORT} ` +
        `UV_FROZEN=1 uv run --project .. minihns web --port ${WEB_PORT} --upstream http://127.0.0.1:${HOST_PORT} --static-dir dist`,
      url: `http://127.0.0.1:${WEB_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
