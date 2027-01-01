#!/bin/bash
# Sinh JSON Schema từ Pydantic, sinh kiểu TypeScript, rồi kiểm bằng tsc.
set -euo pipefail
cd "$(dirname "$0")"; out=$(mktemp -d); cp check.ts "$out"
for m in core sample; do uv run -q --no-project --python 3.13 --with pydantic==2.14.4 models.py $m > "$out/$m.json"; done
cd "$out"; npm init -y >/dev/null; npm i --silent json-schema-to-typescript@15 typescript@5.9 || npm i json-schema-to-typescript typescript@5.9
gen(){ for m in core sample; do npx json2ts --unknownAny --no-additionalProperties -i $m.json -o $1$m.ts; done; }
gen ""; mkdir again; gen again/
diff core.ts again/core.ts && diff sample.ts again/sample.ts && echo "OK sinh hai lần giống nhau"
cat sample.ts core.ts
! grep -nE ':\s*any\b|\bany\[\]' core.ts sample.ts && echo "OK không có any"
npx tsc --noEmit --strict --target es2022 --module esnext --moduleResolution bundler --noUncheckedIndexedAccess check.ts && echo "OK tsc: thu hẹp đúng, dùng sai bị chặn"
