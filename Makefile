.DEFAULT_GOAL := help
SHELL := /bin/bash
SEASON ?= 2023


help:  ## list targets
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

up:
	docker compose up -d --wait

down:
	docker compose down

reset:
	docker compose down -v

psql:
	docker compose exec db psql -U f1 -d f1

download:  ## fetch the Ergast dump (pinned commit)
	./scripts/download_ergast.sh

load: up download  ## rebuild the f1 database: Ergast dump + project SQL
	./scripts/load_ergast.sh

telemetry: up  ## generate SEASON's car telemetry from Ergast lap times (default 2023)
	docker compose exec -T db psql -U f1 -d f1 -X -v ON_ERROR_STOP=1 -v season=$(SEASON) \
		-f - < scripts/generate_telemetry.sql
