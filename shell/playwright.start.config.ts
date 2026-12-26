import { defineConfig, devices } from "@playwright/test";

// 启动引导 E2E 用独立 host/web 与空会话目录：主套件的会话目录带静态夹具，
// 「首次启动」条件只在这个干净宿主上成立。
const HOST_PORT = 19415;
const WEB_PORT = 19425;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";

export default defineConfig({
  testDir: "./e2e",
  testMatch: /start-onboarding\.spec\.ts/,
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        `rm -rf .e2e-start && mkdir -p .e2e-start/ws-default .e2e-start/sessions && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `MINIHNS_CONFIG_DIR=.e2e-start/config ` +
        // 不带 --fixture：这套宿主只验证「用宿主侧 provider 真建会话」，带 fixture 的 mock 会拒。
        `uv run --project .. minihns host --http --port ${HOST_PORT} ` +
        `--allow-auto-approval --workspace .e2e-start/ws-default --session-dir .e2e-start/sessions`,
      url: `http://127.0.0.1:${HOST_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      // 自定义模式拉模型列表要真实 HTTP：本机 OpenAI 兼容桩端点。
      command: `node e2e/stub-openai.mjs 19431`,
      url: `http://127.0.0.1:19431/health`,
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
