// U2/U3/U4/U5/U9：新建、下次运行、启停、警示、说明文案。
// 用法（在 shell/ 下）：UAT_BASE=... UAT_TOKEN=... UAT_WORKSPACE=/abs/ws node <本文件>
import { createRequire } from "node:module";

const require = createRequire(
  process.env.UAT_SHELL_PACKAGE ?? "/workspace/mini-harness-km50jy49/shell/package.json",
);
const { chromium } = require("@playwright/test");

const base = process.env.UAT_BASE ?? "http://127.0.0.1:19420";
const token = process.env.UAT_TOKEN;
const workspace = process.env.UAT_WORKSPACE;
if (!token || !workspace) throw new Error("UAT_TOKEN / UAT_WORKSPACE 未设置");
const shot = process.env.UAT_SHOT_DIR ?? "/tmp/uat-sched";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const calls = [];
page.on("request", (r) => {
  if (r.url().includes(new URL(base).host)) {
    calls.push({ method: r.method(), path: new URL(r.url()).pathname });
  }
});
const count = (method, path) => calls.filter((c) => c.method === method && c.path === path).length;

await page.goto(`${base}/#token=${encodeURIComponent(token)}`, { waitUntil: "networkidle" });
await page.waitForTimeout(1200);
const later = page.getByRole("button", { name: "稍后" });
if (await later.count()) await later.click();
await page.waitForTimeout(300);

await page.getByTestId("schedules-open").click();
await page.getByTestId("schedules-panel").waitFor();
await page.waitForTimeout(500);
console.log("U9 notice:", await page.getByTestId("schedules-notice").innerText());
console.log("U2 GET /api/schedules after open:", count("GET", "/api/schedules"));
await page.screenshot({ path: `${shot}/u9-panel.png`, fullPage: true });

await page.getByTestId("schedule-new").click();
await page.getByTestId("schedule-form").waitFor();
await page.getByTestId("schedule-name").fill("UAT 每日简报");
await page.getByTestId("schedule-prompt").fill("汇总今天的变更");
await page.getByTestId("schedule-workspace").fill(workspace);
await page.getByTestId("schedule-timezone").fill("Asia/Shanghai");
await page.getByTestId("schedule-expression").fill("0 9 * * *");
const created = page.waitForResponse(
  (r) => r.url().endsWith("/api/schedules") && r.request().method() === "POST",
);
await page.getByTestId("schedule-save").click();
const createdResponse = await created;
const task = await createdResponse.json();
console.log(
  "U2 POST status:",
  createdResponse.status(),
  "id:",
  task.id,
  "permissions:",
  JSON.stringify(task.permissions),
);
await page.getByTestId(`schedule-row-${task.id}`).waitFor();
console.log("U2 GET after create (should stay 1):", count("GET", "/api/schedules"));
console.log(
  "U2 row text:",
  (await page.getByTestId(`schedule-row-${task.id}`).innerText()).replace(/\n/g, " | "),
);
await page.screenshot({ path: `${shot}/u2-created.png`, fullPage: true });

console.log("U3 next:", await page.getByTestId(`schedule-next-${task.id}`).innerText());
console.log("U3 result:", await page.getByTestId(`schedule-result-${task.id}`).innerText());

const patch = () =>
  page.waitForResponse(
    (r) => r.url().includes(`/api/schedules/${task.id}`) && r.request().method() === "PATCH",
  );
const toggle = page.getByTestId(`schedule-toggle-${task.id}`);
const p1 = patch();
await toggle.click();
console.log("U4 PATCH1 status:", (await p1).status());
const p2 = patch();
await toggle.click();
console.log("U4 PATCH2 status:", (await p2).status());
await page.waitForTimeout(400);
console.log(
  "U4 PATCH count:",
  count("PATCH", `/api/schedules/${task.id}`),
  "GET count:",
  count("GET", "/api/schedules"),
);
console.log("U4 toggle checked:", await toggle.isChecked());

await page.getByTestId("schedule-new").click();
await page.getByTestId("schedule-permission-danger_full_access").check();
await page.getByTestId("schedule-permission-auto_approval").check();
await page.waitForTimeout(200);
console.log("U5 warnings:", JSON.stringify(await page.getByTestId("schedule-warning").allInnerTexts()));
const postsBeforeCancel = count("POST", "/api/schedules");
await page.screenshot({ path: `${shot}/u5-warnings.png`, fullPage: true });
await page.getByTestId("schedule-cancel").click();
await page.waitForTimeout(200);
console.log("U5 POST after cancel (unchanged):", count("POST", "/api/schedules") === postsBeforeCancel);

console.log("FINAL CALLS:", JSON.stringify(calls));
await browser.close();
