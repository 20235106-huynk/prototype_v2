import { Painter } from "./painter.ts";
import { createRenderer } from "./server.ts";

const {
  // Mặc định chỉ nghe trên máy này; bản triển khai đặt địa chỉ trong mạng nội bộ.
  RENDERER_HOST: host = "127.0.0.1",
  RENDERER_PORT: port = "3100",
  // Địa chỉ của web trong mạng nội bộ.
  RENDERER_WEB_URL: webUrl = "http://localhost:3010",
  RENDERER_SLOTS: slots = "2",
  RENDERER_KEY: key = host === "127.0.0.1" ? "dev" : "",
} = process.env;

if (!key) throw new Error("chưa đặt RENDERER_KEY");
if (!(Number(slots) >= 1)) throw new Error("RENDERER_SLOTS phải từ 1 trở lên");

const painter = new Painter(webUrl);
const server = createRenderer({ key, slots: Number(slots), painter });
server.listen(Number(port), host, () => console.log(`renderer: http://${host}:${port}`));

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, () => {
    server.close();
    void painter.close().finally(() => process.exit());
  });
}
