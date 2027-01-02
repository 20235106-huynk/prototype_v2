/** Dịch vụ đo và chụp slide. Phần đo và chụp làm ở thẻ B3. */
import { createServer, type Server } from "node:http";

export function createRenderer(): Server {
  return createServer((request, response) => {
    const ok = request.method === "GET" && request.url === "/health";
    response.writeHead(ok ? 200 : 404, { "content-type": "application/json" });
    response.end(JSON.stringify(ok ? { status: "ok" } : { code: "not_found" }));
  });
}
