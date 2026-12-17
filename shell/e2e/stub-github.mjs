// E2E 用的最小 GitHub 建单端点：Bearer 里带 `e2e-bad-token` 回 401，其余回 201。
// `/seen` 回最近一次收到的 Authorization，判据用它确认 token 只从宿主这边发出。
import { createServer } from "node:http";

const port = Number(process.argv[2] ?? 19441);
const seen = [];

const server = createServer((request, response) => {
  if (request.method === "GET" && request.url === "/health") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ ok: true }));
    return;
  }
  if (request.method === "GET" && request.url === "/seen") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ requests: seen }));
    return;
  }
  if (request.method === "POST" && request.url === "/repos/vincento666/mini-harness/issues") {
    let raw = "";
    request.on("data", (chunk) => {
      raw += chunk;
    });
    request.on("end", () => {
      const authorization = request.headers.authorization ?? "";
      seen.push({ authorization, body: raw });
      if (authorization.includes("e2e-bad-token")) {
        const payload = { message: "Bad credentials" };
        response.writeHead(401, { "Content-Type": "application/json" });
        response.end(JSON.stringify(payload));
        return;
      }
      const payload = { html_url: `http://127.0.0.1:${port}/issues/7`, number: 7 };
      response.writeHead(201, { "Content-Type": "application/json" });
      response.end(JSON.stringify(payload));
    });
    return;
  }
  response.writeHead(404, { "Content-Type": "application/json" });
  response.end(JSON.stringify({ error: { message: "not found" } }));
});

server.listen(port, "127.0.0.1");
