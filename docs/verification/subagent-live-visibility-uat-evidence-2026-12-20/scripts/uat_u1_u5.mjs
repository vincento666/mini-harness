// 独立壳侧 UAT：U1（运行中子会话可打开）与 U5（侧栏父子关系 / 只读查看）。
// 真实栈：真实 minihns host 子进程 + 真实 minihns web 控制面 + 真实 Chromium（Playwright）。
// 只观测 DOM、网络请求、SSE 帧与子日志，不改产品代码。
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import os from "node:os";
import path from "node:path";

const require = createRequire("/workspace/mini-harness-p2pabwit/shell/package.json");
const { chromium } = require("@playwright/test");

const REPO = "/workspace/mini-harness-p2pabwit";
const CLI = path.join(REPO, ".venv/bin/minihns");
const SHELL_DIST = path.join(REPO, "shell/dist");
const EVID = path.join(
  REPO,
  "docs/verification/subagent-live-visibility-uat-evidence-2026-12-20",
);
const ROOT = fs.mkdtempSync(path.join(os.tmpdir(), "uat-u1u5-"));
const HOST_TOKEN = "uat-host-" + "h".repeat(40);
const WEB_TOKEN = "uat-web-" + "w".repeat(40);
const FIRST_SLEEP = Number(process.env.UAT_FIRST_SLEEP ?? 70);
const SECOND_SLEEP = Number(process.env.UAT_SECOND_SLEEP ?? 20);
const WORKSPACE_TITLE = process.env.UAT_WS_TITLE ?? null;
const PROGRESS = path.join(
  "/workspace/mini-harness-p2pabwit/docs/verification/subagent-live-visibility-uat-evidence-2026-12-20",
  "progress.log",
);

function mark(label, extra) {
  const line = `${new Date().toISOString()} ${label}${extra === undefined ? "" : " " + JSON.stringify(extra)}\n`;
  fs.appendFileSync(PROGRESS, line);
  console.log(line.trimEnd());
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const out = {
  started_at: new Date().toISOString(),
  root: ROOT,
  host_token_len: HOST_TOKEN.length,
  web_token_len: WEB_TOKEN.length,
  first_sleep_s: FIRST_SLEEP,
  second_sleep_s: SECOND_SLEEP,
  steps: {},
  requests: [],
  responses: [],
  http_errors: [],
  console: [],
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

function launch(command, args, options) {
  const logPath = path.join(EVID, options.logName);
  const fd = fs.openSync(logPath, "w");
  const child = spawn(command, args, {
    cwd: options.cwd,
    env: { ...process.env, ...options.env },
    stdio: ["ignore", fd, fd],
  });
  child.on("exit", (code, signal) => {
    out.steps[options.logName + "_exit"] = { code, signal };
  });
  return child;
}

async function waitWebHealth(port, timeoutMs = 40000) {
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
    await sleep(150);
  }
  throw new Error(`web /api/health 超时：${last}`);
}

async function api(method, p, body) {
  return await new Promise((resolve, reject) => {
    const payload = body === undefined ? null : JSON.stringify(body);
    const request = http.request(
      {
        host: "127.0.0.1",
        port: WEB_PORT,
        path: `/api${p}`,
        method,
        agent: false,
        headers: {
          Authorization: `Bearer ${WEB_TOKEN}`,
          ...(payload === null
            ? {}
            : {
                "Content-Type": "application/json",
                "Content-Length": Buffer.byteLength(payload),
              }),
        },
      },
      (response) => {
        let text = "";
        response.setEncoding("utf8");
        response.on("data", (chunk) => {
          text += chunk;
        });
        response.on("end", () => {
          let parsed = null;
          try {
            parsed = text === "" ? null : JSON.parse(text);
          } catch {
            parsed = { raw: text };
          }
          resolve({ status: response.statusCode ?? 0, body: parsed });
        });
      },
    );
    request.setTimeout(10000, () => request.destroy(new Error(`api timeout ${method} ${p}`)));
    request.on("error", reject);
    if (payload !== null) request.write(payload);
    request.end();
  });
}

/** 独立订阅一条 SSE，逐帧记录 event / id / 关键字段；用于父流与子流的事件序列证据。 */
function captureSse(label, url, fileStem) {
  const frames = [];
  const rawLines = [];
  const controller = new AbortController();
  const done = (async () => {
    try {
      const response = await fetch(url, {
        headers: { Authorization: `Bearer ${WEB_TOKEN}`, Accept: "text/event-stream" },
        signal: controller.signal,
      });
      out[fileStem + "_status"] = response.status;
      if (!response.ok) {
        out[fileStem + "_body"] = await response.text();
        return frames;
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      const deadline = Date.now() + 150000;
      while (Date.now() < deadline) {
        const { value, done: ended } = await reader.read();
        if (ended) break;
        buffer += decoder.decode(value, { stream: true });
        let index = buffer.indexOf("\n\n");
        while (index >= 0) {
          const block = buffer.slice(0, index);
          buffer = buffer.slice(index + 2);
          rawLines.push(block);
          const frame = { at: new Date().toISOString() };
          for (const line of block.split("\n")) {
            if (line.startsWith("event: ")) frame.event = line.slice(7);
            else if (line.startsWith("id: ")) frame.id = line.slice(4);
            else if (line.startsWith("data: ")) {
              const text = line.slice(6);
              try {
                const data = JSON.parse(text);
                frame.type = data.type ?? null;
                frame.session_id = data.session_id ?? data.session?.session_id ?? null;
                frame.seq = data.seq ?? null;
                if (frame.event === "snapshot") {
                  frame.snapshot = {
                    session_id: data.session_id,
                    status: data.status,
                    last_seq: data.last_seq,
                    messages: Array.isArray(data.messages) ? data.messages.length : null,
                  };
                }
                if (frame.event === "stream/end") frame.end = data;
              } catch {
                frame.raw = text.slice(0, 200);
              }
            }
          }
          frames.push(frame);
          index = buffer.indexOf("\n\n");
        }
      }
    } catch (error) {
      if (controller.signal.aborted) {
        out[fileStem + "_aborted"] = true;
      } else {
        out[fileStem + "_error"] = String(error);
      }
    }
    fs.writeFileSync(path.join(EVID, `${fileStem}.jsonl`), rawLines.join("\n\n") + "\n");
    return frames;
  })();
  return { frames, done, abort: () => controller.abort() };
}

function parseLog(text) {
  const records = [];
  for (const line of text.split("\n")) {
    if (line.trim() === "") continue;
    try {
      records.push(JSON.parse(line));
    } catch {
      // 尾行可能正在写：跳过。
    }
  }
  records.sort((a, b) => a.seq - b.seq);
  return records;
}

function progressOf(records, lastSeq) {
  let turns = 0;
  let steps = 0;
  const types = {};
  for (const record of records) {
    if (lastSeq !== null && record.seq > lastSeq) continue;
    types[record.type] = (types[record.type] ?? 0) + 1;
    if (record.type === "turn/start") {
      turns += 1;
      steps = 0;
    } else if (record.type === "step/start") {
      steps += 1;
    }
  }
  return {
    turns,
    steps,
    expected_text: turns === 0 ? null : `第 ${turns} 轮 · 第 ${Math.max(steps, 1)} 步`,
    types,
    max_seq: records.length === 0 ? null : records[records.length - 1].seq,
  };
}

function readLog(logPath) {
  try {
    return parseLog(fs.readFileSync(logPath, "utf8"));
  } catch {
    return [];
  }
}

/** 等到 DOM 的 live 文本与子日志（截至 API 给的 last_seq）算出来的值一致。 */
async function sampleProgress(tag, logPath, childId) {
  const tries = [];
  for (let i = 0; i < 6; i += 1) {
    const detail = await api("GET", `/sessions/${childId}`);
    const records = readLog(logPath);
    const progress = progressOf(records, detail.body?.last_seq ?? null);
    const domLive = await page
      .locator('[data-testid="live-latest"] .live-text')
      .innerText()
      .catch(() => null);
    const entry = {
      at: new Date().toISOString(),
      api_status: detail.body?.status ?? null,
      api_turns: detail.body?.turns ?? null,
      api_last_seq: detail.body?.last_seq ?? null,
      api_created_at: detail.body?.created_at ?? null,
      log: progress,
      dom_live: domLive,
      match: domLive !== null && domLive === progress.expected_text,
    };
    tries.push(entry);
    mark(`sampleProgress:${tag}`, { attempt: i, dom: domLive, expected: progress.expected_text });
    if (entry.match) {
      return { tag, match: true, sample: entry, tries };
    }
    await sleep(250);
  }
  return { tag, match: false, sample: tries[tries.length - 1], tries };
}

const U5_DOM = ({ parentId, childId }) => {
  const parentRow = document.querySelector(`[data-testid="session-item-${parentId}"]`);
  const childRow = document.querySelector(`[data-testid="session-item-${childId}"]`);
  if (parentRow === null || childRow === null) {
    return { present: false, parent: parentRow !== null, child: childRow !== null };
  }
  const rect = (element) => {
    const box = element.getBoundingClientRect();
    return {
      x: Math.round(box.x),
      y: Math.round(box.y),
      width: Math.round(box.width),
      height: Math.round(box.height),
    };
  };
  const leftOfName = (element) => {
    const name = element.querySelector(".s-name");
    return name === null ? null : Math.round(name.getBoundingClientRect().x);
  };
  const parentGroup = parentRow.closest('[data-testid="session-group"]');
  const childGroup = childRow.closest('[data-testid="session-group"]');
  const groups = [...document.querySelectorAll('[data-testid="session-group"]')].map((group) => ({
    workspace: group.getAttribute("data-workspace"),
    head: group.querySelector(".group-head")?.innerText?.trim() ?? null,
    items: [...group.querySelectorAll('[data-testid^="session-item-"]')].map((item) => ({
      testid: item.getAttribute("data-testid"),
      subagent: item.getAttribute("data-subagent"),
      status: item.getAttribute("data-status"),
    })),
  }));
  return {
    present: true,
    parent: {
      rect: rect(parentRow),
      name_x: leftOfName(parentRow),
      padding_left: getComputedStyle(parentRow).paddingLeft,
      status: parentRow.getAttribute("data-status"),
      selected: parentRow.getAttribute("data-selected"),
      testid: parentRow.getAttribute("data-testid"),
    },
    child: {
      rect: rect(childRow),
      name_x: leftOfName(childRow),
      padding_left: getComputedStyle(childRow).paddingLeft,
      status: childRow.getAttribute("data-status"),
      subagent: childRow.getAttribute("data-subagent"),
      selected: childRow.getAttribute("data-selected"),
      title: childRow.getAttribute("title"),
      tag: childRow.tagName,
      class: childRow.className,
      testid: childRow.getAttribute("data-testid"),
    },
    same_group: parentGroup !== null && parentGroup === childGroup,
    parent_group_workspace: parentGroup?.getAttribute("data-workspace") ?? null,
    group_head: parentGroup?.querySelector(".group-head")?.innerText?.trim() ?? null,
    child_is_direct_sibling: childRow.parentElement === parentRow.parentElement,
    child_count_in_document: document.querySelectorAll(
      `[data-testid="session-item-${childId}"]`,
    ).length,
    groups,
    child_y_below_parent: rect(childRow).y > rect(parentRow).y,
    child_indent_px: leftOfName(childRow) - leftOfName(parentRow),
  };
};

const U1_DOM = async (page) => {
  const text = async (locator) => locator.innerText().catch(() => null);
  const canvas = page.locator('[data-testid="session-canvas"]');
  const streamEndCount = await page.locator('[data-testid="stream-end"]').count();
  return {
    canvas_session_id: await canvas.getAttribute("data-session-id").catch(() => null),
    canvas_title: await page
      .locator('[data-testid="canvas-current"]')
      .getAttribute("title")
      .catch(() => null),
    header_id_title: await page
      .locator('[data-testid="session-header-id"]')
      .getAttribute("title")
      .catch(() => null),
    header_status: await text(page.locator('[data-testid="session-header-status"]')),
    header_status_tone: await page
      .locator('[data-testid="session-header-status"]')
      .getAttribute("data-tone")
      .catch(() => null),
    header_approval: await text(page.locator('[data-testid="session-header-approval"]')),
    live_text: await text(page.locator('[data-testid="live-latest"] .live-text')),
    live_state: await page
      .locator('[data-testid="live-latest"]')
      .getAttribute("data-state")
      .catch(() => null),
    composer_placeholder: await page
      .locator('[data-testid="composer-input"]')
      .getAttribute("placeholder")
      .catch(() => null),
    composer_disabled: await page
      .locator('[data-testid="composer-input"]')
      .isDisabled()
      .catch(() => null),
    approval_bars: await page.locator('[data-testid="approval-bar"]').count(),
    question_bars: await page.locator('[data-testid="question-bar"]').count(),
    approval_words: (await text(page.locator("body")))?.includes("需要你的审批") ?? null,
    stream_end:
      streamEndCount === 0
        ? null
        : await page
            .locator('[data-testid="stream-end"]')
            .getAttribute("data-reason")
            .catch(() => null),
    replay_note: await page.locator('[data-testid="replay-composer-note"]').count(),
    canvas_text: await text(canvas),
    body_text: await text(page.locator("body")),
  };
};

async function main() {
  fs.mkdirSync(EVID, { recursive: true });
  const state = path.join(ROOT, "state");
  const sessions = path.join(state, "sessions");
  const workspace = path.join(state, "ws");
  fs.mkdirSync(sessions, { recursive: true });
  fs.mkdirSync(workspace, { recursive: true });
  const fixture = path.join(state, "slow-child.json");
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
          content: "先跑第一条慢命令",
          finish_reason: "tool_calls",
          tool_calls: [
            {
              id: "c2",
              name: "bash",
              arguments: { command: `sleep ${FIRST_SLEEP}`, timeout_seconds: FIRST_SLEEP + 10 },
            },
          ],
        },
        {
          content: "再跑第二条慢命令",
          finish_reason: "tool_calls",
          tool_calls: [
            {
              id: "c3",
              name: "bash",
              arguments: { command: `sleep ${SECOND_SLEEP}`, timeout_seconds: SECOND_SLEEP + 10 },
            },
          ],
        },
        { content: "子会话的答案", finish_reason: "stop" },
        { content: "父结束", finish_reason: "stop" },
      ],
      null,
      2,
    ),
    "utf8",
  );

  HOST_PORT = await freePort();
  WEB_PORT = await freePort();
  out.host_port = HOST_PORT;
  out.web_port = WEB_PORT;
  out.fixture = fixture;
  out.sessions_dir = sessions;

  host = launch(
    CLI,
    [
      "host",
      "--http",
      "--port",
      String(HOST_PORT),
      "--session-dir",
      sessions,
      "--workspace",
      workspace,
      "--provider",
      "mock",
      "--fixture",
      fixture,
      "--allow-auto-approval",
    ],
    { cwd: ROOT, env: { MINIHNS_HOST_TOKEN: HOST_TOKEN }, logName: "host.log" },
  );
  web = launch(
    CLI,
    [
      "web",
      "--port",
      String(WEB_PORT),
      "--upstream",
      `http://127.0.0.1:${HOST_PORT}`,
      "--static-dir",
      "shell/dist",
    ],
    {
      cwd: REPO,
      env: { MINIHNS_HOST_TOKEN: HOST_TOKEN, MINIHNS_WEB_TOKEN: WEB_TOKEN },
      logName: "web.log",
    },
  );

  out.web_health = await waitWebHealth(WEB_PORT);
  out.steps.web_health = true;

  const created = await api("POST", "/sessions", {
    workspace,
    provider: "mock",
    fixture,
    approval: "auto",
  });
  out.create = created;
  if (created.status !== 201 || created.body?.session_id === undefined) {
    throw new Error(`建会话失败：${created.status} ${JSON.stringify(created.body)}`);
  }
  const rootId = created.body.session_id;
  out.parent_id = rootId;

  browser = await chromium.launch({ headless: true });
  out.browser_version = browser.version();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  page = await context.newPage();
  page.setDefaultTimeout(20000);
  if (WORKSPACE_TITLE !== null) {
    await page.addInitScript(
      ({ workspacePath, title }) => {
        localStorage.setItem(
          "shell:workspaces:1",
          JSON.stringify({
            version: 1,
            workspaces: [
              {
                id: "uat-ws",
                path: workspacePath,
                title,
                defaults: { preset: "standard" },
                createdAt: "2026-12-20T00:00:00.000Z",
              },
            ],
            order: ["uat-ws"],
            lastSelectedWorkspaceId: "uat-ws",
          }),
        );
      },
      { workspacePath: workspace, title: WORKSPACE_TITLE },
    );
    out.declared_workspace = { path: workspace, title: WORKSPACE_TITLE };
  }
  out.user_agent = await page.evaluate(() => navigator.userAgent).catch(() => null);

  const requestStart = Date.now();
  let requestSeq = 0;
  page.on("request", (request) => {
    const url = request.url();
    if (!url.includes("/api/")) return;
    out.requests.push({
      n: requestSeq++,
      at_ms: Date.now() - requestStart,
      method: request.method(),
      url: url.replace(`http://127.0.0.1:${WEB_PORT}`, ""),
      post: request.postData() ?? null,
    });
  });
  page.on("response", (response) => {
    const url = response.url();
    if (!url.includes("/api/")) return;
    const entry = {
      at_ms: Date.now() - requestStart,
      status: response.status(),
      method: response.request().method(),
      url: url.replace(`http://127.0.0.1:${WEB_PORT}`, ""),
    };
    out.responses.push(entry);
    if (entry.status >= 400) out.http_errors.push(entry);
  });
  page.on("console", (message) => {
    if (message.type() === "error" || message.type() === "warning") {
      out.console.push({ type: message.type(), text: message.text() });
    }
  });

  const childLogPath = () => path.join(sessions, `${out.child_id}.jsonl`);

  try {
    await page.goto(`http://127.0.0.1:${WEB_PORT}/#token=${WEB_TOKEN}`, {
      waitUntil: "domcontentloaded",
    });
    await page.waitForSelector('[data-testid="session-sidebar"]', { timeout: 30000 });
    out.steps.sidebar = true;
    mark("sidebar-ready");
    await page.waitForSelector(`[data-testid="session-item-${rootId}"]`, { timeout: 30000 });
    out.steps.parent_row = true;

    // 用真实壳的 composer 发消息（不是 API 注入），让父轮真实起跑。
    await page.click(`[data-testid="session-item-${rootId}"]`);
    const composer = page.locator('[data-testid="composer-input"]');
    await composer.waitFor({ state: "visible", timeout: 20000 });
    await composer.fill("任务");
    const postWait = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        /\/api\/sessions\/[^/]+\/messages$/.test(response.url()),
      { timeout: 20000 },
    );
    await composer.press("Enter");
    const postResponse = await postWait;
    out.ui_send = { status: postResponse.status(), url: postResponse.url() };
    out.steps.ui_send = postResponse.status() === 202;
    mark("ui-send", out.ui_send);

    // 父流独立订阅：用来证明父流不串子事件。
    const parentSse = captureSse("parent", `http://127.0.0.1:${WEB_PORT}/api/sessions/${rootId}/events?snapshot=1`, "parent-sse");

    // 发现子会话（API 列表），再等壳的侧栏（5 s 轮询）渲染出子行。
    let childEntry = null;
    const discoveryDeadline = Date.now() + 30000;
    while (Date.now() < discoveryDeadline) {
      const listed = await api("GET", "/sessions");
      childEntry = (listed.body?.sessions ?? []).find(
        (session) => session.parent_session_id === rootId,
      );
      if (childEntry !== undefined && childEntry !== null) break;
      await sleep(100);
    }
    if (!childEntry) throw new Error("30 s 内没有出现子会话");
    out.child_first_seen = childEntry;
    out.child_id = childEntry.session_id;
    mark("child-discovered", { child: out.child_id, status: childEntry.status });

    const childRow = `[data-testid="session-item-${out.child_id}"]`;
    await page.waitForSelector(childRow, { timeout: 45000 });
    out.steps.child_row = true;
    mark("child-row-visible");

    // 父会话仍选中时：子代理目录里的运行中子会话条目（live 卡）。
    await page.click(`[data-testid="session-item-${rootId}"]`);
    await page.waitForSelector('[data-testid="session-canvas"][data-session-id="' + rootId + '"]', {
      timeout: 10000,
    });
    const directoryToggle = page.locator('[data-testid="subagent-directory-toggle"]');
    out.directory_toggle_visible = await directoryToggle.isVisible().catch(() => false);
    if (out.directory_toggle_visible) {
      out.directory_label = await directoryToggle.innerText().catch(() => null);
      await directoryToggle.click();
      await page.waitForSelector('[data-testid="subagent-entry"]', { timeout: 5000 });
      out.directory_entries = await page.locator('[data-testid="subagent-entry"]').evaluateAll(
        (nodes) =>
          nodes.map((node) => ({
            session_id: node.getAttribute("data-session-id"),
            text: node.innerText,
          })),
      );
      await page.screenshot({ path: path.join(EVID, "u1-subagent-directory-running.png") });
      await directoryToggle.click();
    }

    // U5 基线：父子嵌套与工作区分组归属。
    out.u5_dom_running = await page.evaluate(U5_DOM, {
      parentId: rootId,
      childId: out.child_id,
    });
    fs.writeFileSync(
      path.join(EVID, "u5-sidebar-dom-running.json"),
      JSON.stringify(out.u5_dom_running, null, 2),
    );
    await page.screenshot({ path: path.join(EVID, "u5-sidebar-child-nested.png") });

    // U1：点开运行中的子会话。
    const beforeOpen = requestSeq;
    await page.click(childRow);
    await page.waitForSelector(
      `[data-testid="session-canvas"][data-session-id="${out.child_id}"]`,
      { timeout: 20000 },
    );
    out.steps.child_canvas = true;
    mark("child-canvas-live");
    await page
      .waitForSelector('[data-testid="live-latest"]', { timeout: 15000 })
      .catch(() => mark("live-latest-wait-timeout"));
    mark("live-latest-visible");
    await sleep(1200);
    out.u1_requests_on_open = out.requests
      .filter((item) => item.n >= beforeOpen)
      .map((item) => `${item.method} ${item.url}`);
    out.u1_dom_running = await U1_DOM(page);
    mark("u1-dom-collected");
    out.u1_child_detail_after_open = await api("GET", `/sessions/${out.child_id}`);
    out.u1_parent_detail_after_open = await api("GET", `/sessions/${rootId}`);
    fs.writeFileSync(
      path.join(EVID, "u1-dom-running.json"),
      JSON.stringify(out.u1_dom_running, null, 2),
    );
    await page.screenshot({ path: path.join(EVID, "u1-child-open-running.png") });
    mark("u1-screenshot-done");

    // 子流独立订阅：事件序列（含 stream/end）证据。
    const childSse = captureSse("child", `http://127.0.0.1:${WEB_PORT}/api/sessions/${out.child_id}/events?snapshot=1`, "child-sse");

    // 采样 1：第一条慢命令进行中（1 轮 1 步）。
    out.u1_sample1 = await sampleProgress("first-sleep", childLogPath(), out.child_id);
    mark("sample1-done", { match: out.u1_sample1.match });

    // 父画布隔离：切回父会话，子会话仍在跑。
    await page.click(`[data-testid="session-item-${rootId}"]`);
    mark("clicked-parent");
    await page.waitForSelector(`[data-testid="session-canvas"][data-session-id="${rootId}"]`, {
      timeout: 10000,
    });
    await sleep(800);
    out.u1_parent_dom = await U1_DOM(page);
    out.u1_parent_leaks_child_answer =
      out.u1_parent_dom.canvas_text?.includes("子会话的答案") ?? null;
    out.u1_parent_leaks_child_command =
      out.u1_parent_dom.canvas_text?.includes(`sleep ${FIRST_SLEEP}`) ?? null;
    out.u1_parent_canvas_has_child_id =
      out.u1_parent_dom.canvas_text?.includes(out.child_id) ?? null;
    await page.screenshot({ path: path.join(EVID, "u1-parent-isolated.png") });
    mark("parent-isolated");

    // 采样 2：第二条慢命令进行中（1 轮 2 步），证明 turns/steps 跟着子日志。
    await page.click(childRow);
    mark("clicked-child-second");
    await page.waitForSelector(
      `[data-testid="session-canvas"][data-session-id="${out.child_id}"]`,
      { timeout: 10000 },
    );
    mark("child-second-canvas");
    const step2Deadline = Date.now() + 70000;
    let step2Text = null;
    while (Date.now() < step2Deadline) {
      step2Text = await page
        .locator('[data-testid="live-latest"] .live-text')
        .innerText()
        .catch(() => null);
      if (step2Text === "第 1 轮 · 第 2 步") break;
      await sleep(250);
    }
    mark("step2-wait-done", { text: step2Text });
    out.u1_step2_dom_before_sample = step2Text;
    out.u1_sample2 = await sampleProgress("second-sleep", childLogPath(), out.child_id);
    mark("sample2-done", { match: out.u1_sample2.match });
    await page.screenshot({ path: path.join(EVID, "u1-child-step2.png") });

    // 等子会话收尾：侧栏行变 ended。
    const endedDeadline = Date.now() + 120000;
    let rowStatus = null;
    while (Date.now() < endedDeadline) {
      rowStatus = await page.getAttribute(childRow, "data-status").catch(() => null);
      if (rowStatus === "ended") break;
      await sleep(250);
    }
    out.u1_row_status_after_end = rowStatus;
    mark("child-ended-row", { status: rowStatus });
    out.u1_child_detail_ended = await api("GET", `/sessions/${out.child_id}`);
    // 父会话（根）收尾后回到 idle，事件流不会 stream/end；等它不再 running 再主动断开。
    const parentIdleDeadline = Date.now() + 15000;
    while (Date.now() < parentIdleDeadline) {
      const parent = await api("GET", `/sessions/${rootId}`);
      if (parent.body?.status !== "running") {
        out.parent_status_after_child_end = parent.body?.status ?? null;
        break;
      }
      await sleep(250);
    }
    parentSse.abort();
    out.parent_sse_frames = await Promise.race([
      parentSse.done,
      sleep(10000).then(() => []),
    ]);
    out.child_sse_frames = await Promise.race([childSse.done, sleep(10000).then(() => [])]);
    mark("sse-collected", {
      parent: out.parent_sse_frames.length,
      child: out.child_sse_frames.length,
    });
    await page.screenshot({ path: path.join(EVID, "u1-child-ended-row.png") });
    mark("screenshot-ended");

    // 收尾后回落只读回放：切走再点开。
    await page.click(`[data-testid="session-item-${rootId}"]`);
    await sleep(600);
    const beforeReplay = requestSeq;
    await page.click(childRow);
    await page.waitForSelector(
      `[data-testid="session-canvas"][data-session-id="${out.child_id}"]`,
      { timeout: 15000 },
    );
    await sleep(1800);
    out.u5_replay_requests = out.requests
      .filter((item) => item.n >= beforeReplay)
      .map((item) => `${item.method} ${item.url}`);
    out.u5_replay_dom = await U1_DOM(page);
    out.u5_replay_dom.has_child_answer =
      out.u5_replay_dom.canvas_text?.includes("子会话的答案") ?? null;
    out.u5_replay_dom.asked_live_events =
      out.u5_replay_requests.some(
        (item) => item.includes(`/sessions/${out.child_id}/events`) && !item.includes("history"),
      );
    out.u5_replay_dom.asked_history = out.u5_replay_requests.some((item) =>
      item.includes(`/sessions/${out.child_id}/history/events`),
    );
    out.u5_replay_dom.post_resume = out.u5_replay_requests.filter(
      (item) => item.startsWith("POST") && item.includes("/resume"),
    ).length;
    fs.writeFileSync(
      path.join(EVID, "u1-dom-replay.json"),
      JSON.stringify(out.u5_replay_dom, null, 2),
    );
    await page.screenshot({ path: path.join(EVID, "u5-child-replay.png") });

    // 侧栏收尾后的几何（子行仍嵌套、状态 ended）。
    out.u5_dom_ended = await page.evaluate(U5_DOM, {
      parentId: rootId,
      childId: out.child_id,
    });
    fs.writeFileSync(
      path.join(EVID, "u5-sidebar-dom-ended.json"),
      JSON.stringify(out.u5_dom_ended, null, 2),
    );

    // 网络与事件序列摘要。
    const parentFrames = out.parent_sse_frames ?? [];
    const childFrames = out.child_sse_frames ?? [];
    const sessionIds = [...new Set(parentFrames.map((frame) => frame.session_id).filter(Boolean))];
    out.parent_sse_summary = {
      frame_count: parentFrames.length,
      event_counts: count(parentFrames.map((frame) => frame.event)),
      session_ids: sessionIds,
      child_session_id_seen: sessionIds.includes(out.child_id),
      child_session_start_seen: parentFrames.some(
        (frame) => frame.event === "session/start" && frame.session_id === out.child_id,
      ),
      end: parentFrames.find((frame) => frame.event === "stream/end")?.end ?? null,
      first_frames: parentFrames.slice(0, 6),
      last_frames: parentFrames.slice(-4),
    };
    out.child_sse_summary = {
      frame_count: childFrames.length,
      event_counts: count(childFrames.map((frame) => frame.event)),
      session_ids: [...new Set(childFrames.map((frame) => frame.session_id).filter(Boolean))],
      types: [...new Set(childFrames.map((frame) => frame.type).filter(Boolean))],
      snapshot: childFrames.find((frame) => frame.event === "snapshot")?.snapshot ?? null,
      end: childFrames.find((frame) => frame.event === "stream/end")?.end ?? null,
      first_frames: childFrames.slice(0, 8),
      last_frames: childFrames.slice(-4),
    };
  } finally {
    out.finished_at = new Date().toISOString();
    fs.writeFileSync(path.join(EVID, "u1-u5.json"), JSON.stringify(out, null, 2));
    fs.writeFileSync(
      path.join(EVID, "dom-snapshots.txt"),
      [
        "=== U1 running canvas ===",
        out.u1_dom_running?.canvas_text ?? "",
        "=== U1 parent canvas (child running) ===",
        out.u1_parent_dom?.canvas_text ?? "",
        "=== U5 replay canvas ===",
        out.u5_replay_dom?.canvas_text ?? "",
      ].join("\n"),
    );
    await browser?.close();
    for (const process of [web, host]) {
      process?.kill("SIGTERM");
    }
    await sleep(1200);
  }
  console.log(
    JSON.stringify(
      {
        parent_id: out.parent_id,
        child_id: out.child_id,
        ui_send: out.ui_send,
        u1_requests_on_open: out.u1_requests_on_open,
        u1_dom_running: out.u1_dom_running,
        u1_sample1: out.u1_sample1,
        u1_sample2: out.u1_sample2,
        u1_row_status_after_end: out.u1_row_status_after_end,
        u1_parent_leaks_child_answer: out.u1_parent_leaks_child_answer,
        u1_parent_leaks_child_command: out.u1_parent_leaks_child_command,
        u5_dom_running: out.u5_dom_running,
        u5_replay_requests: out.u5_replay_requests,
        u5_replay_dom: out.u5_replay_dom,
        parent_sse_summary: out.parent_sse_summary,
        child_sse_summary: out.child_sse_summary,
        http_errors: out.http_errors,
      },
      null,
      2,
    ),
  );
}

function count(values) {
  const map = {};
  for (const value of values) {
    if (value === null || value === undefined) continue;
    map[value] = (map[value] ?? 0) + 1;
  }
  return map;
}

let HOST_PORT = 0;
let WEB_PORT = 0;
let page = null;
let browser = null;
let host = null;
let web = null;

main().catch((error) => {
  out.error = { message: String(error), stack: error?.stack ?? null };
  fs.writeFileSync(path.join(EVID, "u1-u5.json"), JSON.stringify(out, null, 2));
  fs.writeFileSync(path.join(EVID, "u1-u5-error.txt"), String(error?.stack ?? error));
  console.error(error);
  process.exitCode = 1;
});
