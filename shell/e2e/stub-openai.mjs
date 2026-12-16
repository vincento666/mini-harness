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

const server = createServer((request, response) => {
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
