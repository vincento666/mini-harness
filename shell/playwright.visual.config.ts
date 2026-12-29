import { defineConfig, devices } from "@playwright/test";

// 视觉审计截图用独立 host/web 与端口：不进主门禁（主配置的 testIgnore 排除了
// visual-audit.spec.ts），因为它会往 docs/verification 写 PNG，属于验收取证而非门禁判据。
// 其余配置与主套件保持一致。
const HOST_PORT = 19413;
const WEB_PORT = 19423;
const HOST_TOKEN = "e2e-host-token-0123456789abcdef0123";
const WEB_TOKEN = "e2e-web-token-0123456789abcdef0123";

export default defineConfig({
  testDir: "./e2e",
  testMatch: /visual-audit\.spec\.ts/,
  timeout: 90_000,
  fullyParallel: false,
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${WEB_PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        `rm -rf .e2e-visual && mkdir -p .e2e-visual/ws-default .e2e-visual/sessions && ` +
        `MINIHNS_HOST_TOKEN=${HOST_TOKEN} MINIHNS_E2E_KEY=e2e-stub-key ` +
        `uv run --project .. minihns host --http --port ${HOST_PORT} --fixture e2e/fixtures/turns.json ` +
        `--allow-auto-approval --workspace .e2e-visual/ws-default --session-dir .e2e-visual/sessions`,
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
