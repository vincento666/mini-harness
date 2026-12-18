import { defineConfig, devices } from "@playwright/test";

/** 验收侧独立探针配置：自己起 host/web，端口与仓库门禁配置错开。 */
const HOST_PORT = 19511;
const WEB_PORT = 19521;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";
const SHELL = "/tmp/verify/repo/shell";
const PROJECT = "/tmp/verify/repo";

export default defineConfig({
  testDir: "/tmp/verify/probe/specs",
  outputDir: "/tmp/verify/probe/test-results",
  timeout: 90_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "off" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `node /tmp/verify/probe/slow-stub.mjs 19531`,
      url: `http://127.0.0.1:19531/health`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command:
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `MINIHNS_CONFIG_DIR=/tmp/verify/synth/config ` +
        `uv run --project ${PROJECT} minihns host --http --port ${HOST_PORT} ` +
        `--allow-auto-approval ` +
        `--workspace /tmp/verify/synth/ws --session-dir /tmp/verify/synth/sessions`,
      cwd: SHELL,
      url: `http://127.0.0.1:${HOST_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: { UV_FROZEN: "1" },
    },
    {
      command:
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_WEB_TOKEN=${WEB_TOKEN} ` +
        `uv run --project ${PROJECT} minihns web --port ${WEB_PORT} ` +
        `--upstream http://127.0.0.1:${HOST_PORT} --static-dir dist`,
      cwd: SHELL,
      url: `http://127.0.0.1:${WEB_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: { UV_FROZEN: "1" },
    },
  ],
});
