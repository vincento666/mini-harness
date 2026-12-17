// E2E 用的最小 OpenAI 兼容端点：只回一条固定回答，让「切到非 mock provider」有真实 HTTP 可打。
// 同时支持非流式与 SSE（宿主带增量 sink 时走流式，`data: ... [DONE]` 是它的收尾判据）。
import { createServer } from "node:http";

const port = Number(process.argv[2] ?? 19431);
const answer = process.argv[3] ?? "B 的回答";
const completion = {
  id: "stub-1",
  object: "chat.completion",
  created: 0,
  model: "stub-model",
  choices: [{ index: 0, message: { role: "assistant", content: answer }, finish_reason: "stop" }],
  usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 },
};

// `/models` 只用于启动引导的「拉模型列表」：Bearer 不校验，回两条固定模型。
const models = {
  object: "list",
  data: [
    { id: "stub-model", object: "model" },
    { id: "stub-model-2", object: "model" },
  ],
};

// 长任务复现端点 `/paced/v1/*`：按节奏逐片吐，而不是一次写完。
// 第 1 次调用先给几片思考，再发一个 `bash sleep N` 的工具调用（长任务窗口）；
// 工具结果回来后的调用按 `STUB_PACE_MS` 的顺序吐 `STUB_TEXT_CHUNKS` 片正文（长流式正文）。
// 按请求体里有没有工具结果分流，不靠全局调用计数：多个用例共用一个桩进程时也不会串。
const PACE_MS = Number(process.env.STUB_PACE_MS ?? 20);
const TEXT_CHUNKS = Number(process.env.STUB_TEXT_CHUNKS ?? 400);
const BASH_SLEEP = Number(process.env.STUB_BASH_SLEEP ?? 6);

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function sseLine(delta, finishReason = null) {
  return (
    `data: ${JSON.stringify({
      id: "paced-1",
      object: "chat.completion.chunk",
      created: 0,
      model: "stub-model",
      choices: [{ index: 0, delta, finish_reason: finishReason }],
    })}\n\n`
  );
}

function sawToolResult(raw) {
  try {
    const messages = JSON.parse(raw)?.messages;
    return Array.isArray(messages) && messages.some((message) => message?.role === "tool");
  } catch {
    return false;
  }
}

async function pacedStream(response, withToolResult) {
  response.writeHead(200, {
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache",
    Connection: "keep-alive",
  });
  if (!withToolResult) {
    for (let index = 0; index < 40; index += 1) {
      response.write(sseLine({ reasoning_content: `第 ${index + 1} 段思考：先跑个长命令。` }));
      await wait(PACE_MS);
    }
    response.write(
      sseLine({
        tool_calls: [
          {
            index: 0,
            id: "call_paced_bash",
            type: "function",
            function: { name: "bash", arguments: "" },
          },
        ],
      }),
    );
    await wait(PACE_MS);
    response.write(
      sseLine({
        tool_calls: [{ index: 0, function: { arguments: `{"command":"sleep ${BASH_SLEEP}"}` } }],
      }),
    );
    response.write(sseLine({}, "tool_calls"));
    response.write("data: [DONE]\n\n");
    response.end();
    return;
  }
  for (let index = 0; index < TEXT_CHUNKS; index += 1) {
    response.write(sseLine({ content: `第 ${index + 1} 句流式正文，说明这一步在做什么。` }));
    await wait(PACE_MS);
  }
  response.write(sseLine({}, "stop"));
  response.write("data: [DONE]\n\n");
  response.end();
}

const server = createServer((request, response) => {
  if (request.url?.startsWith("/paced/v1/")) {
    if (request.method === "GET" && request.url === "/paced/v1/models") {
      response.writeHead(200, { "Content-Type": "application/json" });
      response.end(JSON.stringify(models));
      return;
    }
    if (request.method === "POST" && request.url === "/paced/v1/chat/completions") {
      let raw = "";
      request.on("data", (chunk) => {
        raw += chunk;
      });
      request.on("end", () => void pacedStream(response, sawToolResult(raw)));
      return;
    }
  }
  if (request.method === "GET" && request.url === "/health") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ ok: true }));
    return;
  }
  if (request.method === "GET" && request.url === "/v1/models") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify(models));
    return;
  }
  if (request.method === "POST" && request.url === "/v1/chat/completions") {
    let raw = "";
    request.on("data", (chunk) => {
      raw += chunk;
    });
    request.on("end", () => {
      let stream = false;
      try {
        stream = JSON.parse(raw)?.stream === true;
      } catch {
        stream = false;
      }
      if (!stream) {
        response.writeHead(200, { "Content-Type": "application/json" });
        response.end(JSON.stringify(completion));
        return;
      }
      response.writeHead(200, {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
      });
      const chunk = {
        id: "stub-1",
        object: "chat.completion.chunk",
        created: 0,
        model: "stub-model",
        choices: [{ index: 0, delta: { content: answer }, finish_reason: null }],
      };
      const stop = {
        id: "stub-1",
        object: "chat.completion.chunk",
        created: 0,
        model: "stub-model",
        choices: [{ index: 0, delta: {}, finish_reason: "stop" }],
        usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 },
      };
      response.write(`data: ${JSON.stringify(chunk)}\n\n`);
      response.write(`data: ${JSON.stringify(stop)}\n\n`);
      response.write("data: [DONE]\n\n");
      response.end();
    });
    return;
  }
  response.writeHead(404, { "Content-Type": "application/json" });
  response.end(JSON.stringify({ error: { message: "not found" } }));
});

server.listen(port, "127.0.0.1");
