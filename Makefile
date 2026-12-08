.DEFAULT_GOAL := help
SHELL := /bin/bash
SEASON ?= 2023
DBUSER ?= f1

# Targets are commands, not files. Without this, `make app` or `make bench` would do nothing
# once app/ and bench/ directories exist ("is up to date").
.PHONY: help up down reset psql download load sql telemetry bench charts analysis concurrency app demo example report


help:  ## list targets
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

up:
	docker compose up -d --wait

down:
	docker compose down

reset:
	docker compose down -v

psql:  ## open psql; DBUSER=alice or bob for a non-superuser session
	docker compose exec db psql -U $(DBUSER) -d f1

download:  ## fetch the Ergast dump (pinned commit)
	./scripts/download_ergast.sh

load: up download  ## rebuild the f1 database: Ergast dump + project SQL
	./scripts/load_ergast.sh

sql: up  ## re-apply sql/NN_*.sql to the existing database (keeps telemetry)
	@for f in sql/[0-9][0-9]_*.sql; do echo "==> $$f"; \
		docker compose exec -T -e PGOPTIONS='-c client_min_messages=warning' db \
		psql -U f1 -d f1 -X -q -v ON_ERROR_STOP=1 -f - < $$f || exit 1; done

telemetry: up  ## generate SEASON's car telemetry from Ergast lap times (default 2023)
	docker compose exec -T db psql -U f1 -d f1 -X -v ON_ERROR_STOP=1 -v season=$(SEASON) \
		-f - < scripts/generate_telemetry.sql

bench: up  ## run experiments X1–X5 (needs a fresh `make load telemetry`) → results/
	uv run python -m bench.run

charts:  ## draw results/charts/*.png and results/tables/*.{png,md} from results/*.csv
	uv run python -m bench.charts

analysis: up  ## check data quality, run the statistical tests and draw their charts → results/
	uv run python -m analysis.run

concurrency: up  ## two non-superusers at once: parallel queries, MVCC, lost update, deadlock
	uv run python -m demo.concurrency $(ARGS)

example: up  ## run one SQL example from demo/sql, e.g. make example N=2 (no N lists them)
	@f=$$(ls demo/sql/$(N)_*.sql 2>/dev/null); \
	if [ -z "$$f" ]; then echo "Usage: make example N=<number>"; ls demo/sql; exit 0; fi; \
	docker compose exec -T db sh -c 'psql -U f1 -d f1 -X -a -v ON_ERROR_STOP=1 -f - 2>&1' < $$f   # one stream keeps errors in order

# reinstall only when the lock file changes
app/frontend/node_modules: app/frontend/bun.lock
	cd app/frontend && bun install --frozen-lockfile && touch node_modules

app: up app/frontend/node_modules  ## build and start the web app on http://localhost:8000
	cd app/frontend && bun --bun run build
	uv run uvicorn app.main:app --port 8000

report:  ## draw the ER diagram and build report/report.pdf from report/report.md
	uv run python report/er_diagram.py
	uv run --group report python report/build.py

demo:  ## start everything for the live demo (database, frontend, backend) and open the browser
	./scripts/demo.sh
