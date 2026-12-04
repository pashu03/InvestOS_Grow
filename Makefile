.PHONY: up down logs backend frontend seed test test-backend test-frontend test-e2e lint migrate

up:            ## Build and start the full stack
	docker compose up --build -d

down:          ## Stop the stack
	docker compose down

logs:          ## Tail backend logs
	docker compose logs -f backend worker

backend:       ## Run the API locally with reload
	cd backend && uvicorn app.main:app --reload --port 8000

frontend:      ## Run the Next.js dev server
	cd frontend && npm run dev

seed:          ## Reseed demo data (local)
	cd backend && python -m app.demo.seed

migrate:       ## Apply migrations (local)
	cd backend && alembic upgrade head

test: test-backend test-frontend

test-backend:
	cd backend && PYTHONIOENCODING=utf-8 python -m pytest -q

test-frontend:
	cd frontend && npm run typecheck && npm test

test-e2e:      ## Needs both servers running
	cd frontend && npm run test:e2e

lint:
	cd frontend && npm run lint
