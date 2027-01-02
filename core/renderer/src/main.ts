import { createRenderer } from "./server.ts";

const port = Number(process.env.RENDERER_PORT ?? 3100);
// Mặc định chỉ nghe trên máy này; bản triển khai đặt địa chỉ trong mạng nội bộ.
const host = process.env.RENDERER_HOST ?? "127.0.0.1";
createRenderer().listen(port, host, () => console.log(`renderer: http://${host}:${port}`));
