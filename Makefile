# Lệnh trên máy lập trình. Kiểm kiểu, test nặng và build chạy trên GitHub Actions.
.PHONY: setup db dev-api dev-worker dev-web dev-renderer check lock

setup:  ## Cài thư viện của core
	cd core/api && uv sync --locked
	cd core && pnpm install --frozen-lockfile

db:  ## Bật PostgreSQL của máy lập trình và đưa lên bản mới nhất
	docker compose -f compose.dev.yaml up -d --wait
	cd core/api && uv run lecture-core migrate

dev-api:
	cd core/api && uv run uvicorn lecture_core.app:create_app --factory --reload --port 8010

dev-worker:
	cd core/api && uv run lecture-core worker

dev-web:
	cd core && LECTURE_DEV_API=http://localhost:8010 pnpm --filter @core/web dev

dev-renderer:
	cd core && pnpm --filter @core/renderer dev

check:  ## Kiểm tra nhanh, vài giây
	cd core/api && uv run ruff check ../.. && uv run ruff format --check ../..
	cd core/api && uv run pytest -q ../../tools/tests
	uv run --no-project tools/boundary.py

lock:  ## Chạy sau khi đổi thư viện ở core hoặc package
	uv run --no-project tools/lock.py
