// C-02 独立 UAT 的壳侧观察（真实 host + 真实 web 控制面 + 真实 Chromium）。
// 只观测：侧栏子会话行（data-status）、父会话 transcript 文本、宿主 HTTP 响应与 durable 日志。
// 不改产品代码；取消走产品自己的 REST 面（壳本 change 不提供取消按钮）。
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import os from "node:os";
import path from "node:path";

const require = createRequire("/workspace/mini-harness-jvxoojg1/shell/package.json");
const { chromium } = require("@playwright/test");

const REPO = "/workspace/mini-harness-jvxoojg1";
const EVID = path.join(REPO, "docs/verification/subagent-live-control-uat-evidence");
const ROOT = fs.mkdtempSync(path.join(os.tmpdir(), "c02-web-"));
const HOST_TOKEN = "uat-host-" + "h".repeat(40);
const WEB_TOKEN = "uat-web-" + "w".repeat(40);
const SLEEP_SECONDS = Number(process.env.UAT_SLEEP ?? 40);
const SESSIONS = path.join(ROOT, "sessions");
const WORKSPACE = path.join(ROOT, "ws");
fs.mkdirSync(SESSIONS, { recursive: true });
fs.mkdirSync(WORKSPACE, { recursive: true });

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const out = { started_at: new Date().toISOString(), root: ROOT, steps: {}, facts: {} };
const log = (label, extra) => {
  const line = `${new Date().toISOString()} ${label}${extra === undefined ? "" : " " + JSON.stringify(extra)}`;
  console.log(line);
  fs.appendFileSync(path.join(EVID, "web-progress.log"), line + "\n");
};

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

function launch(args, options) {
  const fd = fs.openSync(path.join(EVID, options.logName), "w");
  const child = spawn(
    "uv",
    ["run", "--frozen", "minihns", ...args],
    {
      cwd: REPO,
      env: { ...process.env, ...options.env },
      stdio: ["ignore", fd, fd],
    },
  );
  child.on("exit", (code, signal) => {
    out.steps[options.logName + "_exit"] = { code, signal };
  });
  return child;
}

async function waitWebHealth(port, timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs;
  let last = null;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/api/health`, {
        headers: { Authorization: `Bearer ${WEB_TOKEN}` },
      });
      if (response.ok) return await response.json();
      last = `status ${response.status}`;
    } catch (error) {
      last = String(error);
    }
    await sleep(200);
  }
  throw new Error(`web /api/health 超时：${last}`);
}

function api(port, method, p, body) {
  const payload = body === undefined ? null : JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const request = http.request(
      {
        host: "127.0.0.1",
        port,
        path: `/api${p}`,
        method,
        agent: false,
        headers: {
          Authorization: `Bearer ${WEB_TOKEN}`,
          ...(payload === null
            ? {}
            : { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(payload) }),
        },
      },
      (response) => {
        let text = "";
        response.setEncoding("utf8");
        response.on("data", (chunk) => (text += chunk));
        response.on("end", () => {
          let parsed = null;
          try {
            parsed = text === "" ? null : JSON.parse(text);
          } catch {
            parsed = { raw: text };
          }
          resolve({ status: response.statusCode ?? 0, body: parsed, text });
        });
      },
    );
    request.setTimeout(15000, () => request.destroy(new Error(`api timeout ${method} ${p}`)));
    request.on("error", reject);
    if (payload !== null) request.write(payload);
    request.end();
  });
}

function readLog(sessionId) {
  const file = path.join(SESSIONS, `${sessionId}.jsonl`);
  if (!fs.existsSync(file)) return [];
  return fs
    .readFileSync(file, "utf8")
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line) => JSON.parse(line));
}

async function waitFor(predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const value = await predicate();
    if (value) return value;
    await sleep(150);
  }
  throw new Error(`超时：${label}`);
}

const fixture = path.join(ROOT, "single-child.json");
fs.writeFileSync(
  fixture,
  JSON.stringify(
    [
      {
        content: "派一个子代理",
        finish_reason: "tool_calls",
        tool_calls: [{ id: "c1", name: "subagent", arguments: { task: "慢任务" } }],
      },
      {
        content: "先跑一条慢命令",
        finish_reason: "tool_calls",
        tool_calls: [
          {
            id: "c2",
            name: "bash",
            arguments: { command: `sleep ${SLEEP_SECONDS}`, timeout_seconds: SLEEP_SECONDS + 10 },
          },
        ],
      },
      { content: "父结束", finish_reason: "stop" },
    ],
    null,
    2,
  ),
  "utf8",
);

let host;
let web;
let browser;

try {
  const hostPort = await freePort();
  const webPort = await freePort();
  out.host_port = hostPort;
  out.web_port = webPort;
  out.host_token_len = HOST_TOKEN.length;
  out.web_token_len = WEB_TOKEN.length;

  host = launch(
    [
      "host",
      "--http",
      "--host",
      "127.0.0.1",
      "--port",
      String(hostPort),
      "--session-dir",
      SESSIONS,
      "--workspace",
      WORKSPACE,
      "--allow-auto-approval",
    ],
    { env: { MINIHNS_HOST_TOKEN: HOST_TOKEN, UV_LINK_MODE: "copy" }, logName: "host.log" },
  );
  web = launch(
    [
      "web",
      "--host",
      "127.0.0.1",
      "--port",
      String(webPort),
      "--upstream",
      `http://127.0.0.1:${hostPort}`,
      "--static-dir",
      "shell/dist",
    ],
    {
      env: { MINIHNS_HOST_TOKEN: HOST_TOKEN, MINIHNS_WEB_TOKEN: WEB_TOKEN, UV_LINK_MODE: "copy" },
      logName: "web.log",
    },
  );
  out.health = await waitWebHealth(webPort);
  out.steps.web_health = true;

  const created = await api(webPort, "POST", "/sessions", {
    workspace: WORKSPACE,
    provider: "mock",
    fixture,
    approval: "auto",
  });
  if (created.status !== 201) throw new Error(`建会话失败：${created.status} ${created.text}`);
  const rootId = created.body.session_id;
  out.parent_id = rootId;

  browser = await chromium.launch({ headless: true });
  out.browser = browser.version();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);

  await page.goto(`http://127.0.0.1:${webPort}/#token=${WEB_TOKEN}`, {
    waitUntil: "domcontentloaded",
  });
  await page.waitForSelector('[data-testid="session-sidebar"]');
  await page.waitForSelector(`[data-testid="session-item-${rootId}"]`);
  out.steps.sidebar = true;

  await page.click(`[data-testid="session-item-${rootId}"]`);
  const composer = page.locator('[data-testid="composer-input"]');
  await composer.waitFor({ state: "visible" });
  await composer.fill("任务");
  const sending = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      /\/api\/sessions\/[^/]+\/messages$/.test(response.url()),
  );
  await composer.press("Enter");
  const sent = await sending;
  out.ui_send = { status: sent.status(), url: sent.url() };
  out.steps.ui_send = sent.status() === 202;
  log("ui-send", out.ui_send);

  const childEntry = await waitFor(
    async () => {
      const listed = await api(webPort, "GET", "/sessions");
      return (listed.body?.sessions ?? []).find(
        (item) => item.parent_session_id === rootId && item.status === "running",
      );
    },
    30000,
    "运行中的子会话出现在 /sessions",
  );
  const childId = childEntry.session_id;
  out.child_id = childId;
  out.child_entry = childEntry;
  log("child-running", { child: childId });

  const row = page.locator(`[data-testid="session-item-${childId}"]`);
  await row.waitFor({ state: "visible" });
  out.dom_running = {
    row_text: await row.innerText(),
    data_status: await row.getAttribute("data-status"),
    canvas_status: await page
      .locator('[data-testid="session-header-status"]')
      .first()
      .getAttribute("data-status")
      .catch(() => null),
  };
  await page.screenshot({ path: path.join(EVID, "web-u1-child-running.png") });
  log("dom-running", out.dom_running);

  // 取消：产品自己的宿主 HTTP 面（经 web 控制面反代）。
  const cancelled = await api(webPort, "POST", `/sessions/${childId}/cancel`);
  out.cancel = { status: cancelled.status, body: cancelled.body };
  log("cancel", out.cancel);

  await waitFor(
    async () => {
      const listed = await api(webPort, "GET", "/sessions");
      const item = (listed.body?.sessions ?? []).find((entry) => entry.session_id === childId);
      return item !== undefined && item.status === "ended" ? item : null;
    },
    60000,
    "子会话在列表里收敛为 ended",
  );
  out.child_after = await waitFor(
    async () => {
      const listed = await api(webPort, "GET", "/sessions");
      return (listed.body?.sessions ?? []).find((entry) => entry.session_id === childId);
    },
    5000,
    "子会话条目",
  );
  // 侧栏靠轮询刷新：等 DOM 的 data-status 也变成 ended。
  await waitFor(
    async () => (await row.getAttribute("data-status")) === "ended",
    45000,
    "侧栏子会话行 data-status=ended",
  );
  out.dom_ended = {
    row_text: await row.innerText(),
    data_status: await row.getAttribute("data-status"),
  };
  await page.screenshot({ path: path.join(EVID, "web-u1-child-ended.png") });
  log("dom-ended", out.dom_ended);

  // 父轮收尾：读 durable 日志（真实 host 写的文件），并与壳里看到的父 transcript 对照。
  await waitFor(
    async () => readLog(rootId).some((record) => record.type === "turn/end"),
    90000,
    "父 turn/end",
  );
  await sleep(1500);
  const parentRecords = readLog(rootId);
  const turnEnds = parentRecords.filter((record) => record.type === "turn/end");
  const toolResults = parentRecords.filter((record) => record.type === "tool/result");
  out.parent = {
    turn_ends: turnEnds.map((record) => record.payload),
    abort_records: parentRecords.filter((record) => record.type === "error/abort").length,
    tool_results: toolResults.map((record) => record.payload),
  };
  const childRecords = readLog(childId);
  out.child = {
    tail: childRecords.slice(-5).map((record) => ({
      type: record.type,
      stop_reason: record.payload?.stop_reason ?? null,
    })),
    types: childRecords.map((record) => record.type),
  };

  await page.click(`[data-testid="session-item-${rootId}"]`);
  await page.waitForSelector(`[data-testid="session-canvas"][data-session-id="${rootId}"]`);
  await sleep(1200);
  // 结束态的交互组默认收起：点开才看得到步骤与工具卡正文（壳的既有交互，不是本 change 的面）。
  const expand = page.locator('[aria-label="展开这次交互"]').first();
  out.dom_expand_available = await expand.isVisible().catch(() => false);
  if (out.dom_expand_available) {
    await expand.click();
    await sleep(800);
  }
  const stepToggles = page.locator('[aria-label^="展开"], [aria-label^="收起"]');
  const toggles = await stepToggles.count();
  for (let index = 0; index < toggles; index += 1) {
    const label = await stepToggles.nth(index).getAttribute("aria-label");
    if (label !== null && label.startsWith("展开")) {
      await stepToggles.nth(index).click().catch(() => {});
      await sleep(200);
    }
  }
  await sleep(600);
  const canvasText = await page.locator('[data-testid="session-canvas"]').innerText();
  out.dom_parent = {
    has_aborted_summary: canvasText.includes("（ABORTED）"),
    has_child_id: canvasText.includes(childId),
    excerpt: canvasText.slice(-600),
  };
  await page.screenshot({ path: path.join(EVID, "web-u2-parent-transcript.png") });
  log("dom-parent", {
    has_aborted_summary: out.dom_parent.has_aborted_summary,
    has_child_id: out.dom_parent.has_child_id,
  });

  out.verdict = {
    child_running_seen: out.dom_running.data_status === "running",
    cancel_202: out.cancel.status === 202 && out.cancel.body?.cancelled === true,
    child_ended_in_list: out.child_after?.status === "ended",
    sidebar_shows_ended: out.dom_ended.data_status === "ended",
    child_tail_aborted:
      out.child.tail.at(-1)?.type === "session/end" &&
      out.child.tail.at(-1)?.stop_reason === "ABORTED",
    parent_model_completed:
      out.parent.turn_ends.length === 1 &&
      out.parent.turn_ends[0].stop_reason === "MODEL_COMPLETED",
    parent_no_abort: out.parent.abort_records === 0,
    parent_result_no_receipt:
      out.parent.tool_results.length === 1 &&
      out.parent.tool_results[0].subagent === undefined &&
      out.parent.tool_results[0].outcome === "OK",
  };
  // 壳的工具卡默认折叠（U1/U2 的判据在 durable 记录与宿主响应上，不在折叠正文里）：
  // 这里只记录观察，不计入判决。
  out.notes = {
    dom_aborted_summary_visible_after_expand: out.dom_parent.has_aborted_summary,
    dom_canvas_excerpt: out.dom_parent.excerpt,
  };
  fs.writeFileSync(path.join(EVID, "web-observation.json"), JSON.stringify(out, null, 2));
  log("verdict", out.verdict);
  const failed = Object.entries(out.verdict).filter(([, value]) => !value);
  console.log(failed.length === 0 ? "WEB PASS" : `WEB ISSUES ${JSON.stringify(failed)}`);
  process.exitCode = failed.length === 0 ? 0 : 1;
} catch (error) {
  out.error = String(error);
  fs.writeFileSync(path.join(EVID, "web-observation.json"), JSON.stringify(out, null, 2));
  console.error("WEB FAILED", error);
  process.exitCode = 2;
} finally {
  if (browser) await browser.close().catch(() => {});
  for (const child of [web, host]) {
    if (!child) continue;
    child.kill("SIGTERM");
  }
  await sleep(800);
}
