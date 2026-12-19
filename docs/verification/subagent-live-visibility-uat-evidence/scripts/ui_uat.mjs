// 独立 UAT：壳侧 U1 / U2（壳不发变更请求、只读）/ U4（ended 后回落回放）/ U5（侧栏父子关系）
// 自建脚本，不复用仓库里的 e2e 断言；只观测 DOM、网络请求与截图。
import { chromium } from "@playwright/test";
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const ROOT = "/tmp/uat-run";
const EVID = path.join(ROOT, "evidence");
const SHELL = "/tmp/uat-vis/shell";
const CLI = "/tmp/uat-vis/.venv/bin/minihns";
const HOST_PORT = 19471;
const WEB_PORT = 19481;
const HOST_TOKEN = "ui-uat-host-token-" + "a".repeat(24);
const WEB_TOKEN = "ui-uat-web-token-" + "b".repeat(24);
const CHILD_SLEEP = 45;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const out = { host_port: HOST_PORT, web_port: WEB_PORT, child_sleep: CHILD_SLEEP };

function start(cmd, args, opts) {
  const log = fs.openSync(path.join(EVID, opts.name + ".txt"), "w");
  return spawn(cmd, args, {
    cwd: opts.cwd,
    env: { ...process.env, ...opts.env },
    stdio: ["ignore", log, log],
  });
}

async function waitHealth(url, headers) {
  const deadline = Date.now() + 30000;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { headers });
      if (response.ok) return await response.json();
    } catch {
      /* not up yet */
    }
    await sleep(100);
  }
  throw new Error(`health 超时：${url}`);
}

async function api(method, p, body) {
  const response = await fetch(`http://127.0.0.1:${WEB_PORT}/api${p}`, {
    method,
    headers: { Authorization: `Bearer ${WEB_TOKEN}`, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  return { status: response.status, body: text ? JSON.parse(text) : null };
}

async function main() {
  fs.mkdirSync(EVID, { recursive: true });
  const state = path.join(ROOT, "ui-state");
  fs.rmSync(state, { recursive: true, force: true });
  const sessions = path.join(state, "sessions");
  const workspace = path.join(state, "ws");
  fs.mkdirSync(sessions, { recursive: true });
  fs.mkdirSync(workspace, { recursive: true });
  const fixture = path.join(state, "slow.json");
  fs.writeFileSync(
    fixture,
    JSON.stringify([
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
            arguments: { command: `sleep ${CHILD_SLEEP}`, timeout_seconds: 60 },
          },
        ],
      },
      { content: "子会话的答案", finish_reason: "stop" },
      { content: "父结束", finish_reason: "stop" },
    ]),
  );

  const host = start(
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
    { cwd: ROOT, env: { MINIHNS_HOST_TOKEN: HOST_TOKEN }, name: "ui-host" },
  );
  out.host_health = await waitHealth(`http://127.0.0.1:${HOST_PORT}/health`);

  const web = start(
    CLI,
    [
      "web",
      "--port",
      String(WEB_PORT),
      "--upstream",
      `http://127.0.0.1:${HOST_PORT}`,
      "--static-dir",
      "dist",
    ],
    {
      cwd: SHELL,
      env: { MINIHNS_HOST_TOKEN: HOST_TOKEN, MINIHNS_WEB_TOKEN: WEB_TOKEN },
      name: "ui-web",
    },
  );
  out.web_health = await waitHealth(`http://127.0.0.1:${WEB_PORT}/api/health`, {
    Authorization: `Bearer ${WEB_TOKEN}`,
  });

  const created = await api("POST", "/sessions", {
    workspace,
    provider: "mock",
    fixture,
    approval: "auto",
  });
  out.create_status = created.status;
  const rootId = created.body.session_id;

  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const requests = [];
  page.on("request", (req) => {
    const url = req.url();
    if (url.includes("/api/")) requests.push({ method: req.method(), url, body: req.postData() });
  });
  const consoleErrors = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  const httpErrors = [];
  page.on("response", (res) => {
    if (res.status() >= 400) httpErrors.push({ status: res.status(), url: res.url() });
  });

  out.steps = {};
  try {
    await page.goto(`http://127.0.0.1:${WEB_PORT}/#token=${WEB_TOKEN}`, {
      waitUntil: "domcontentloaded",
    });
    await page.waitForSelector('[data-testid="session-sidebar"]', { timeout: 20000 });
    out.steps.sidebar_visible = true;

    // 父会话在列表里出现后发消息（侧栏 5 s 轮询）。
    await page.waitForSelector(`[data-testid="session-item-${rootId}"]`, { timeout: 20000 });
    const posted = await api("POST", `/sessions/${rootId}/messages`, { content: "任务" });
    out.post_status = posted.status;

    // 等子条目出现（API 侧），再等侧栏渲染出子行。
    let childId = null;
    const deadline = Date.now() + 30000;
    while (Date.now() < deadline) {
      const listed = await api("GET", "/sessions");
      const entry = listed.body.sessions.find((s) => s.parent_session_id === rootId);
      if (entry) {
        childId = entry.session_id;
        out.child_at_discovery = entry;
        break;
      }
      await sleep(100);
    }
    out.child_id = childId;
    if (childId === null) throw new Error("没有出现子会话");

    const childRow = `[data-testid="session-item-${childId}"]`;
    await page.waitForSelector(childRow, { timeout: 20000 });
    out.steps.child_row_visible = true;
    const before = requests.length;

    // U5：父子关系几何——子行紧跟在父行之后、同属一个分组容器、水平缩进更大。
    const geometry = await page.evaluate(
      ({ root, child }) => {
        const parentRow = document.querySelector(`[data-testid="session-item-${root}"]`);
        const childRowEl = document.querySelector(`[data-testid="session-item-${child}"]`);
        if (parentRow === null || childRowEl === null) return null;
        const group = childRowEl.closest('[data-testid="session-group"]');
        const parentGroup = parentRow.closest('[data-testid="session-group"]');
        const box = (el) => {
          const r = el.getBoundingClientRect();
          return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width) };
        };
        const nameX = (el) => {
          const span = el.querySelector(".s-name");
          return span === null ? null : Math.round(span.getBoundingClientRect().x);
        };
        return {
          parent: box(parentRow),
          child: box(childRowEl),
          parent_name_x: nameX(parentRow),
          child_name_x: nameX(childRowEl),
          child_padding_left: getComputedStyle(childRowEl).paddingLeft,
          parent_padding_left: getComputedStyle(parentRow).paddingLeft,
          same_group: group !== null && group === parentGroup,
          group_header_text: group === null ? null : (group.querySelector(".group-head")?.innerText ?? null),
          child_attributes: {
            subagent: childRowEl.getAttribute("data-subagent"),
            status: childRowEl.getAttribute("data-status"),
            title: childRowEl.getAttribute("title"),
          },
          group_workspace: group?.getAttribute("data-workspace") ?? null,
          child_inside_group_items: childRowEl.parentElement === parentRow.parentElement,
          sibling_count_in_group: childRowEl.parentElement?.querySelectorAll("[data-testid^='session-item-']").length ?? null,
          parent_row_count: document.querySelectorAll("[data-session-menu-root]").length,
        };
      },
      { root: rootId, child: childId },
    );
    out.u5_geometry = geometry;
    await page.screenshot({ path: path.join(EVID, "u1-sidebar-before-click.png"), fullPage: false });

    // U1：点开运行中的子会话。
    await page.click(childRow);
    await sleep(2500);
    const afterOpen = requests.slice(before);
    out.u1_requests = afterOpen.map((r) => `${r.method} ${r.url.replace(`http://127.0.0.1:${WEB_PORT}`, "")}`);
    const childApi = (suffix) =>
      afterOpen.filter((r) => r.url.includes(`/sessions/${childId}${suffix}`));
    out.u1 = {
      asked_snapshot: childApi("/events?snapshot=1").length > 0,
      asked_live_events: afterOpen.some(
        (r) => r.url.includes(`/sessions/${childId}/events`) && !r.url.includes("snapshot=1"),
      ),
      asked_history: afterOpen.some((r) => r.url.includes(`/sessions/${childId}/history/events`)),
      post_messages: afterOpen.filter((r) => r.method === "POST" && r.url.includes("/messages")).length,
      post_resume: afterOpen.filter((r) => r.method === "POST" && r.url.includes("/resume")).length,
      composer_placeholder: await page
        .locator("textarea.composer-input")
        .first()
        .getAttribute("placeholder"),
      composer_disabled: await page.locator("textarea.composer-input").first().isDisabled(),
      approval_bar: await page.locator('[data-testid="approval-bar"]').count(),
      question_bar: await page.locator('[data-testid="question-bar"]').count(),
      header_approval: await page.locator('[data-testid="session-header-approval"]').count(),
      canvas_has_child_text: (await page.locator("body").innerText()).includes("先跑一条慢命令"),
      canvas_has_child_answer: (await page.locator("body").innerText()).includes("子会话的答案"),
      body_text_excerpt: (await page.locator("main").innerText().catch(() => "")).slice(0, 400),
    };
    // U2：打开不等于运行——子会话状态仍 running。
    out.u2_child_status_after_open = (await api("GET", `/sessions/${childId}`)).body.status;
    out.u2_parent_status = (await api("GET", `/sessions/${rootId}`)).body.status;
    out.u1_status_line = await page.locator("body").innerText();
    await page.screenshot({ path: path.join(EVID, "u1-child-open-running.png") });

    // 等子会话收尾（U4）。
    const endDeadline = Date.now() + CHILD_SLEEP * 1000 + 30000;
    let rowStatus = null;
    let polledAt = null;
    while (Date.now() < endDeadline) {
      rowStatus = await page.getAttribute(childRow, "data-status");
      if (rowStatus === "ended") {
        polledAt = new Date().toISOString();
        break;
      }
      await sleep(200);
    }
    out.u4_row_status = rowStatus;
    out.u4_row_became_ended_at = polledAt;
    out.u4_connection_text = (await page.locator("body").innerText()).slice(0, 600);
    await page.screenshot({ path: path.join(EVID, "u4-child-ended.png") });

    const beforeSecond = requests.length;
    await page.click(`[data-testid="session-item-${rootId}"]`);
    await sleep(1500);
    const betweenClicks = requests.slice(beforeSecond);
    const beforeThird = requests.length;
    await page.click(childRow);
    await sleep(2500);
    const afterSecond = requests.slice(beforeThird);
    out.u4_switching_to_parent_requests = betweenClicks.map(
      (r) => `${r.method} ${r.url.replace(`http://127.0.0.1:${WEB_PORT}`, "")}`,
    );
    out.u4_requests = afterSecond.map(
      (r) => `${r.method} ${r.url.replace(`http://127.0.0.1:${WEB_PORT}`, "")}`,
    );
    out.u4 = {
      asked_history: afterSecond.some((r) => r.url.includes(`/sessions/${childId}/history/events`)),
      asked_live_events: afterSecond.some(
        (r) => r.url.includes(`/sessions/${childId}/events`) && !r.url.includes("history"),
      ),
      post_resume: afterSecond.filter((r) => r.method === "POST").length,
      canvas_has_child_answer: (await page.locator("body").innerText()).includes("子会话的答案"),
      composer_placeholder: await page
        .locator("textarea.composer-input")
        .first()
        .getAttribute("placeholder"),
    };
    await page.screenshot({ path: path.join(EVID, "u4-child-replay.png") });
    out.console_errors = consoleErrors;
    out.http_errors = httpErrors;
    out.all_requests = requests.map((r) => `${r.method} ${r.url.replace(`http://127.0.0.1:${WEB_PORT}`, "")}`);
  } finally {
    await context.close();
    await browser.close();
    for (const p of [web, host]) {
      p.kill("SIGTERM");
    }
    await sleep(1500);
  }
  fs.writeFileSync(path.join(EVID, "ui.json"), JSON.stringify(out, null, 2));
  const { u1_status_line, u4_connection_text, all_requests, ...rest } = out;
  console.log(JSON.stringify(rest, null, 2).slice(0, 7000));
}

main().catch((error) => {
  fs.writeFileSync(path.join(EVID, "ui-error.txt"), String(error && error.stack));
  console.error(error);
  process.exit(1);
});
