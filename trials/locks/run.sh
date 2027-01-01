#!/bin/bash
# Dựng repo thu nhỏ: core khóa riêng, deploy khóa chung, package có thư viện riêng ở cả hai phía.
set -euo pipefail
R=$(mktemp -d); cd "$R"; export UV_PYTHON=3.13 NEXT_TELEMETRY_DISABLED=1
say(){ echo; echo "=== $*"; }
mkdir -p core/{api/lecture_core,contract/lecture_contract,contract-ts,web/app,web/generated} packages/sample/{backend/pkg_sample,frontend} deploy
cat > core/contract/pyproject.toml <<'X'
[project]
name = "lecture-contract"
version = "1"
requires-python = ">=3.13"
dependencies = ["pydantic>=2.12"]
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
X
echo 'VERSION = 1' > core/contract/lecture_contract/__init__.py
cat > core/api/pyproject.toml <<'X'
[project]
name = "lecture-core"
version = "1"
requires-python = ">=3.13"
dependencies = ["lecture-contract", "fastapi>=0.120"]
[tool.uv.sources]
lecture-contract = { path = "../contract", editable = true }
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
X
cat > core/api/lecture_core/__init__.py <<'X'
from importlib.metadata import entry_points
def load():
    ok, off = {}, {}
    for e in entry_points(group="lecture_core.packages"):
        try: ok[e.name] = e.load()
        except Exception as x: off[e.name] = repr(x)
    return ok, off
X
cat > packages/sample/backend/pyproject.toml <<'X'
[project]
name = "pkg-sample"
version = "1"
requires-python = ">=3.13"
dependencies = ["lecture-contract", "python-slugify"]
[project.entry-points."lecture_core.packages"]
sample = "pkg_sample:PACKAGE"
broken = "pkg_sample.missing:PACKAGE"
[tool.uv.sources]
lecture-contract = { path = "../../../core/contract", editable = true }
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
X
echo 'from slugify import slugify; import lecture_contract; PACKAGE = {"id": slugify("Sample")}' > packages/sample/backend/pkg_sample/__init__.py
cat > deploy/pyproject.toml <<'X'
[project]
name = "deploy"
version = "1"
requires-python = ">=3.13"
dependencies = ["lecture-core", "pkg-sample"]
[tool.uv]
package = false
[tool.uv.sources]
lecture-core = { path = "../core/api", editable = true }
pkg-sample = { path = "../packages/sample/backend", editable = true }
X
cat > compare.py <<'X'
import sys, tomllib
v = [{p["name"]: p.get("version") for p in tomllib.load(open(f, "rb"))["package"]} for f in sys.argv[1:3]]
bad = {n: (x, v[1].get(n)) for n, x in v[0].items() if v[1].get(n) != x}
print("lệch:", bad or "không"); sys.exit(bool(bad))
X
say "Python: khóa core với pydantic cũ, khóa deploy tự do"
(cd core/api && uv lock -q --upgrade-package pydantic==2.12.0)
(cd deploy && uv lock -q)
python3 compare.py core/api/uv.lock deploy/uv.lock && { echo "SAI: phải phát hiện lệch"; exit 1; } || echo "OK phát hiện lệch"
say "Python: lấy phiên bản của core làm ràng buộc cho deploy"
(cd core/api && uv export -q --frozen --no-hashes --no-header --no-annotate | grep '==') > pins.txt
python3 - <<'X'
pins = [l.strip() for l in open("pins.txt")]
p = "deploy/pyproject.toml"; s = open(p).read()
open(p, "w").write(s.replace("[tool.uv]\n", "[tool.uv]\nconstraint-dependencies = [" + ",".join(repr(x) for x in pins) + "]\n"))
X
(cd deploy && uv lock -q); python3 compare.py core/api/uv.lock deploy/uv.lock; echo "OK hai file khóa khớp"
(cd deploy && uv sync -q --frozen && .venv/bin/python -c "import lecture_core; ok,off=lecture_core.load(); print(ok,off); assert ok=={'sample':{'id':'sample'}} and 'broken' in off"); echo "OK tìm thấy package, package hỏng không kéo theo core"
say "Python: package đòi phiên bản xung đột"
cp packages/sample/backend/pyproject.toml keep.toml; sed -i 's/"python-slugify"/"python-slugify","pydantic<2.11"/' packages/sample/backend/pyproject.toml
(cd deploy && uv lock 2>&1 | tail -4) && grep -q . /dev/null || true
(cd deploy && uv lock -q 2>/dev/null) && { echo "SAI: phải báo xung đột"; exit 1; } || echo "OK xung đột bị chặn lúc khóa"
cp keep.toml packages/sample/backend/pyproject.toml

say "Web: dựng repo"
echo '{"name":"@core/contract","version":"1.0.0","main":"index.ts","types":"index.ts"}' > core/contract-ts/package.json
echo 'export type Block = { id: string; Canvas: React.FC };' | cat <(echo 'import type React from "react";') - > core/contract-ts/index.ts
sed -i 's/"types":"index.ts"/"types":"index.ts","devDependencies":{"@types\/react":"^19"}/' core/contract-ts/package.json
cat > core/web/package.json <<'X'
{"name":"@core/web","version":"1.0.0","private":true,"scripts":{"gen":"node gen.mjs","build":"node gen.mjs && next build"},
"dependencies":{"@core/contract":"workspace:*","next":"^16","react":"^19","react-dom":"^19"},"devDependencies":{"typescript":"^5.9","@types/react":"^19","@types/node":"^22"}}
X
cat > core/web/gen.mjs <<'X'
import { writeFileSync } from "node:fs";
const ids = (process.env.LECTURE_PACKAGES ?? "").split(",").filter(Boolean);
writeFileSync("generated/packages.ts", `import type { Block } from "@core/contract";\n` + ids.map((i) => `import ${i} from "../../../packages/${i}/frontend/index";\n`).join("") + `export const packages: Record<string, Block[]> = { ${ids.join(", ")} };\n`);
X
cat > core/web/next.config.mjs <<'X'
import path from "node:path";
export default { output: "export", turbopack: { root: path.resolve(import.meta.dirname, "../..") } };
X
echo 'export default function L({children}:{children:React.ReactNode}){return <html><body>{children}</body></html>}' > core/web/app/layout.tsx
echo '"use client"; import { packages } from "../generated/packages"; export default function P(){return <main>goi:{Object.keys(packages).join()||"khong"}{Object.values(packages).flat().map(b=><b.Canvas key={b.id}/>)}</main>}' > core/web/app/page.tsx
echo '{"compilerOptions":{"strict":true,"jsx":"react-jsx","module":"esnext","moduleResolution":"bundler","target":"es2022","lib":["dom","es2022"],"noEmit":true,"skipLibCheck":true,"esModuleInterop":true,"allowJs":true,"incremental":true,"isolatedModules":true,"resolveJsonModule":true,"plugins":[{"name":"next"}]},"include":["**/*.ts","**/*.tsx",".next/types/**/*.ts"],"exclude":["node_modules"]}' > core/web/tsconfig.json
echo '{"name":"@pkg/sample","version":"1.0.0","dependencies":{"@core/contract":"workspace:*","clsx":"^2"},"peerDependencies":{"react":"^19"},"devDependencies":{"@types/react":"^19"}}' > packages/sample/frontend/package.json
echo '"use client"; import { useState } from "react"; import clsx from "clsx"; import type { Block } from "@core/contract";
function Canvas(){const [n,set]=useState(7);return <button className={clsx("rieng",n>1&&"to")} onClick={()=>set(n+1)}>khoi-mau-{n}</button>}
export default [{ id: "sample.card", Canvas }] satisfies Block[];' > packages/sample/frontend/index.tsx
printf 'packages:\n  - contract-ts\n  - web\nallowBuilds:\n  sharp: false\n' > core/pnpm-workspace.yaml
echo '{"name":"core","private":true}' > core/package.json; echo '{"name":"deploy","private":true}' > deploy/package.json
printf 'packages:\n  - ../core/contract-ts\n  - ../core/web\n  - ../packages/*/frontend\nallowBuilds:\n  sharp: false\n' > deploy/pnpm-workspace.yaml
clean(){ find . -name node_modules -prune -exec rm -rf {} +; rm -rf core/web/.next core/web/out; }
say "Web: core một mình, không có packages/ và deploy/"
(cd core && pnpm install --silent --lockfile-only)
mkdir away; mv packages deploy away/; clean
(cd core && pnpm install --frozen-lockfile --silent && pnpm --filter @core/web build | tail -5); grep -q 'khong' core/web/out/index.html; ! grep -q khoi-mau core/web/out/index.html; echo "OK core build một mình"
(cd core/api && rm -rf .venv && uv sync -q --frozen && .venv/bin/python -c "import lecture_core; assert lecture_core.load()==({},{})"); echo "OK máy chủ core chạy một mình"
mv away/* .; clean
say "Web: bản triển khai có package (workspace ở deploy/ trỏ ra ngoài)"
if (cd deploy && pnpm install --silent && test -e ../packages/sample/frontend/node_modules/clsx && test -e ../core/web/node_modules/next); then D=deploy; echo "OK workspace ở deploy/ dùng được"
else echo "KHÔNG: workspace ở deploy/ không nhận thư mục ngoài; thử đặt ở gốc repo"; clean; sed 's#\.\./##' deploy/pnpm-workspace.yaml > pnpm-workspace.yaml; echo '{"name":"root","private":true}' > package.json; pnpm install --silent; D=.; echo "OK workspace ở gốc dùng được"; fi
clean; (cd $D && pnpm install --frozen-lockfile --silent && LECTURE_PACKAGES=sample pnpm --filter @core/web build | tail -5)
grep -oE 'khoi-mau-[^<]*(<!-- -->)?7|class="rieng to"' core/web/out/index.html | head; grep -q 'class="rieng to"' core/web/out/index.html; echo "OK khối của package có mặt, dùng thư viện riêng, một bản React"
say "Web: so phiên bản hai file khóa"
for f in core/pnpm-lock.yaml $D/pnpm-lock.yaml; do sed -n '/^packages:/,/^snapshots:/p' $f | grep -oE "^  '?[^ ]+@[0-9][^:']*" | tr -d " '" | sort > $(echo $f | tr / _).v; done
comm -23 core_pnpm-lock.yaml.v $(echo $D/pnpm-lock.yaml | tr / _).v > miss; cat miss; test ! -s miss && echo "OK mọi thư viện của core cùng phiên bản"
