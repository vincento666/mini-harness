import { defineConfig, devices } from "@playwright/test";

// 已结束会话自动恢复 E2E 用独立 host/web 与端口：共享宿主的变更用量上限
// （120 次/60s）会被主套件挤满，恢复用例需要干净的限流窗口。其余配置与主套件保持一致。
const HOST_PORT = 19413;
const WEB_PORT = 19423;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";

export default defineConfig({
  testDir: "./e2e",
  testMatch: /resume-on-open\.spec\.ts/,
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        `rm -rf .e2e-resume && mkdir -p .e2e-resume/ws-default .e2e-resume/sessions && ` +
        `cp e2e/fixtures/0123456789abcdef0123456789abcdef.jsonl ` +
        `.e2e-resume/sessions/0123456789abcdef0123456789abcdef.jsonl && ` +
        `cp e2e/fixtures/child-session.jsonl ` +
        `.e2e-resume/sessions/abcdef0123456789abcdef0123456789.jsonl && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `uv run --project .. minihns host --http --port ${HOST_PORT} --fixture e2e/fixtures/turns.json ` +
        `--allow-auto-approval --workspace .e2e-resume/ws-default --session-dir .e2e-resume/sessions`,
      url: `http://127.0.0.1:${HOST_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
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
