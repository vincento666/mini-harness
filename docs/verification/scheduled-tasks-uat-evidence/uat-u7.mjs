// U7：宿主重启后用同一配置目录打开面板，读任务行与启用态。
// 用法（在 shell/ 下）：UAT_BASE=... UAT_TOKEN=... UAT_TASK_ID=<id> node <本文件>
import { createRequire } from "node:module";

const require = createRequire(
  process.env.UAT_SHELL_PACKAGE ?? "/workspace/mini-harness-km50jy49/shell/package.json",
);
const { chromium } = require("@playwright/test");

const base = process.env.UAT_BASE ?? "http://127.0.0.1:19420";
const token = process.env.UAT_TOKEN;
const taskId = process.env.UAT_TASK_ID;
if (!token || !taskId) throw new Error("UAT_TOKEN / UAT_TASK_ID 未设置");
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.goto(`${base}/#token=${encodeURIComponent(token)}`, { waitUntil: "networkidle" });
await page.waitForTimeout(1200);
const later = page.getByRole("button", { name: "稍后" });
if (await later.count()) await later.click();
await page.getByTestId("schedules-open").click();
await page.getByTestId("schedules-panel").waitFor();
const row = page.getByTestId(`schedule-row-${taskId}`);
await row.waitFor();
console.log("U7 row:", (await row.innerText()).replace(/\n+/g, " | "));
console.log("U7 enabled:", await page.getByTestId(`schedule-toggle-${taskId}`).isChecked());
await page.screenshot({ path: process.env.UAT_SHOT ?? "/tmp/uat-sched/u7-restart.png", fullPage: true });
await browser.close();
