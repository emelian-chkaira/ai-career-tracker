.PHONY: help setup db api worker web test test-backend test-web lint format e2e build

help:          ## list the commands
	@grep -E "^[a-z0-9-]+:.*##" $(MAKEFILE_LIST) | sed -E "s/:.*## /\t/"
setup:         ## install everything and create the database
	./setup.sh --no-start
db:            ## start Postgres (port 5433)
	docker compose up -d db
api:           ## run the API on http://localhost:8787
	./backend/run.sh api
worker:        ## run one crawler worker
	./backend/run.sh worker
web:           ## run the web app with live reload
	cd frontend && npm run dev
test: test-backend test-web  ## run backend and web tests
test-backend:  ## backend tests (needs the database)
	cd backend && .venv/bin/python -m pytest -q
test-web:      ## web unit tests and type check
	cd frontend && npx tsc --noEmit && npm test
lint:          ## look for mistakes and check the layout (as CI does)
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .
	cd frontend && npm run lint && npm run format:check
format:        ## apply the layout and the safe lint fixes
	cd backend && .venv/bin/ruff check --fix . && .venv/bin/ruff format .
	cd frontend && npm run format
e2e:           ## browser tests against a running app
	cd frontend && npx playwright test
build:         ## production build of the web app
	cd frontend && npm run build
