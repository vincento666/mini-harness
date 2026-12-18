// 验收侧自造的慢端点：走真实 HTTP + SSE，第一片正文故意迟到 SLOW_MS，
// 好让「请求已发出、首块未到、还没有任何 usage」这个流式状态持续可观察。
import { createServer } from "node:http";

const port = Number(process.argv[2] ?? 19531);
const SLOW_MS = Number(process.env.SLOW_FIRST_CHUNK_MS ?? 6000);

function sse(delta, finish = null) {
  return `data: ${JSON.stringify({
    id: "slow-1",
    object: "chat.completion.chunk",
    created: 0,
    model: "stub-model",
    choices: [{ index: 0, delta, finish_reason: finish }],
  })}\n\n`;
}

const server = createServer((request, response) => {
  if (request.method === "GET" && request.url === "/health") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ ok: true }));
    return;
  }
  if (request.method === "GET" && request.url === "/v1/models") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ object: "list", data: [{ id: "stub-model", object: "model" }] }));
    return;
  }
  if (request.method === "POST" && request.url === "/v1/chat/completions") {
    request.resume();
    request.on("end", async () => {
      response.writeHead(200, {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
      });
      // 先沉默 SLOW_MS：这段时间宿主已经写了 model/request，但一个 chunk 都没有。
      await new Promise((resolve) => setTimeout(resolve, SLOW_MS));
      response.write(sse({ content: "慢" }));
      await new Promise((resolve) => setTimeout(resolve, 50));
      response.write(sse({ content: "回答" }));
      response.write(sse({}, "stop"));
      response.write("data: [DONE]\n\n");
      response.end();
    });
    return;
  }
  response.writeHead(404, { "Content-Type": "application/json" });
  response.end(JSON.stringify({ error: "not found" }));
});

server.listen(port, "127.0.0.1", () => {
  process.stdout.write(`slow stub on ${port}, first chunk after ${SLOW_MS}ms\n`);
});
