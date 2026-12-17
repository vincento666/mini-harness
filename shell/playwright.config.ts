import { defineConfig, devices } from "@playwright/test";

const HOST_PORT = 19411;
const WEB_PORT = 19421;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";

export default defineConfig({
  testDir: "./e2e",
  // UAT 场次、P1.5 通知与模型切换用例用独立配置（独立 host/web 与令牌），不进门禁主套件。
  testIgnore: [
    /uat-independent\.spec\.ts/,
    /p15-notify\.spec\.ts/,
    /model-switch\.spec\.ts/,
    /permission-switch\.spec\.ts/,
    /resume-on-open\.spec\.ts/,
    /start-onboarding\.spec\.ts/,
    // 视觉审计只产出截图（写 docs/verification），不进默认门禁。
    /visual-audit\.spec\.ts/,
    // 反馈弹窗截图用独立 host/home（未配置态要在干净目录上成立），不进默认门禁。
    /feedback-visual\.spec\.ts/,
  ],
  timeout: 60_000,
  fullyParallel: false,
  // 宿主上限 4 个活会话（MAX_SESSIONS），并行 worker 会互相挤爆；串行跑。
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        `rm -rf .e2e && mkdir -p .e2e/ws-default .e2e/sessions && ` +
        `cp e2e/fixtures/0123456789abcdef0123456789abcdef.jsonl ` +
        `.e2e/sessions/0123456789abcdef0123456789abcdef.jsonl && ` +
        `cp e2e/fixtures/accounting.jsonl ` +
        `.e2e/sessions/fedcba9876543210fedcba9876543210.jsonl && ` +
        `cp e2e/fixtures/v1-attempt.jsonl ` +
        `.e2e/sessions/feedfacefeedfacefeedfacefeedface.jsonl && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `MINIHNS_CONFIG_DIR=.e2e/config MINIHNS_HOME=.e2e/home ` +
        `MINIHNS_FEEDBACK_API=http://127.0.0.1:19441 ` +
        `uv run --project .. minihns host --http --port ${HOST_PORT} --fixture e2e/fixtures/turns.json ` +
        `--allow-auto-approval --workspace .e2e/ws-default --session-dir .e2e/sessions`,
      url: `http://127.0.0.1:${HOST_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      // 会话内切到非 mock provider 的 E2E：本机 OpenAI 兼容桩端点（固定回答「B 的回答」）。
      command: `node e2e/stub-openai.mjs 19431`,
      url: `http://127.0.0.1:19431/health`,
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      // 意见反馈建单的 E2E：本机 GitHub 桩，门禁不联网。
      command: `node e2e/stub-github.mjs 19441`,
      url: `http://127.0.0.1:19441/health`,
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
