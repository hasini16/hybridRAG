.PHONY: up down logs migrate test lint typecheck eval frontend-dev frontend-build

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f api

migrate:
	cd backend && alembic upgrade head

lint:
	cd backend && ruff check app tests

typecheck:
	cd backend && mypy app

test:
	cd backend && pytest -v

eval:
	python3 -m evals.run_ab_eval

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build
