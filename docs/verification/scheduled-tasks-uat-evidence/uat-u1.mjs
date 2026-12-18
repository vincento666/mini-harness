// U1：模拟旧宿主（/api/health 的 capabilities 无 schedules 键），验壳的能力门控与请求数。
// 用法（在 shell/ 下）：UAT_BASE=http://127.0.0.1:19420 UAT_TOKEN=<web token> node <本文件>
import { createRequire } from "node:module";

const require = createRequire(
  process.env.UAT_SHELL_PACKAGE ?? "/workspace/mini-harness-km50jy49/shell/package.json",
);
const { chromium } = require("@playwright/test");

const base = process.env.UAT_BASE ?? "http://127.0.0.1:19420";
const token = process.env.UAT_TOKEN;
if (!token) throw new Error("UAT_TOKEN 未设置");
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const scheduleCalls = [];
page.on("request", (r) => {
  if (new URL(r.url()).pathname === "/api/schedules") scheduleCalls.push(r.method());
});

await page.route("**/api/health", async (route) => {
  const response = await route.fetch();
  const body = await response.json();
  delete body.capabilities.schedules;
  await route.fulfill({ response, json: body });
});

await page.goto(`${base}/#token=${encodeURIComponent(token)}`, { waitUntil: "networkidle" });
await page.waitForTimeout(1500);
const later = page.getByRole("button", { name: "稍后" });
if (await later.count()) await later.click();
await page.waitForTimeout(500);
console.log(
  "health schedules key:",
  await page.evaluate(async () => {
    const response = await fetch("/api/health", {
      headers: { Authorization: "Bearer " + localStorage.getItem("minihns.web.token") },
    });
    return JSON.stringify((await response.json()).capabilities);
  }),
);
console.log("U1 schedules-open count:", await page.getByTestId("schedules-open").count());
console.log("U1 /api/schedules requests:", JSON.stringify(scheduleCalls));
await page.screenshot({ path: process.env.UAT_SHOT ?? "/tmp/uat-sched/u1-old-host.png", fullPage: true });
await browser.close();
