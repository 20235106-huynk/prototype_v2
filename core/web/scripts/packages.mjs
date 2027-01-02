/**
 * Sinh danh sách package đóng gói cùng web. Chạy trước `dev`, `build` và `typecheck`.
 *
 * LECTURE_PACKAGES là các thư mục package, tính từ gốc repo, cách nhau bằng dấu phẩy.
 * Bỏ trống thì core được build một mình.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "../../..");
const out = path.resolve(import.meta.dirname, "../generated");
const folders = (process.env.LECTURE_PACKAGES ?? "").split(",").map((x) => x.trim()).filter(Boolean);

const versions = {};
const imports = [];
for (const folder of folders) {
  const id = path.basename(folder);
  if (!/^[a-z][a-z0-9_]*$/.test(id) || id in versions) {
    throw new Error(`LECTURE_PACKAGES: mã "${id}" sai hoặc bị trùng`);
  }
  const manifest = JSON.parse(readFileSync(path.join(root, folder, "package.json"), "utf8"));
  if (manifest.name !== `@pkg/${id}`) throw new Error(`${folder}: tên phải là @pkg/${id}`);
  versions[id] = manifest.version;
  const entry = path.relative(out, path.join(root, folder, "frontend/index"));
  imports.push(`import pkg_${id} from ${JSON.stringify(entry.split(path.sep).join("/"))};`);
}

mkdirSync(out, { recursive: true });
writeFileSync(
  path.join(out, "packages.ts"),
  `// File sinh ra, không sửa tay. Chỉ đọc trong component chạy ở trình duyệt ("use client").
import type { PackageView } from "@core/contract";
${imports.join("\n")}

export const packages: PackageView[] = [${Object.keys(versions).map((id) => `pkg_${id}`).join(", ")}];
`,
);
// Máy chủ đọc file này để so hai bên (LECTURE_WEB_PACKAGES_FILE).
writeFileSync(path.join(out, "packages.json"), `${JSON.stringify(versions, null, 2)}\n`);
console.log(`Package trong bản web: ${Object.keys(versions).join(", ") || "không có"}`);
