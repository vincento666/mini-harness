import { defineConfig, devices } from "@playwright/test";

// 反馈弹窗截图用独立 host/web 与空 home：主套件的 home 里可能有上一次记住的 token，
// 「未配置」这一态必须在干净目录上成立。
const HOST_PORT = 19417;
const WEB_PORT = 19427;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";

export default defineConfig({
  testDir: "./e2e",
  testMatch: /feedback-visual\.spec\.ts/,
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        `rm -rf .e2e-feedback && mkdir -p .e2e-feedback/ws-default .e2e-feedback/sessions && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `MINIHNS_CONFIG_DIR=.e2e-feedback/config MINIHNS_HOME=.e2e-feedback/home ` +
        `MINIHNS_FEEDBACK_API=http://127.0.0.1:19442 ` +
        `uv run --project .. minihns host --http --port ${HOST_PORT} --fixture e2e/fixtures/turns.json ` +
        `--allow-auto-approval --workspace .e2e-feedback/ws-default ` +
        `--session-dir .e2e-feedback/sessions`,
      url: `http://127.0.0.1:${HOST_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `node e2e/stub-github.mjs 19442`,
      url: `http://127.0.0.1:19442/health`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command:
        `npm run build && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_WEB_TOKEN=${WEB_TOKEN} ` +
        `uv run --project .. minihns web --port ${WEB_PORT} ` +
        `--upstream http://127.0.0.1:${HOST_PORT} --static-dir dist`,
      url: `http://127.0.0.1:${WEB_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
