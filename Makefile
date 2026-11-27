.DEFAULT_GOAL := help
SHELL := /bin/bash
SEASON ?= 2023

.PHONY: help up down reset psql download load ingest synthetic bench charts app

help:  ## list targets
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-10s %s\n", $$1, $$2}'

up:  ## start PostgreSQL (Docker) and wait until it's ready
	docker compose up -d --wait

down:  ## stop PostgreSQL (data is kept)
	docker compose down

reset:  ## stop PostgreSQL and DELETE its data volume
	docker compose down -v

psql:  ## open an interactive psql shell on the f1 database
	docker compose exec db psql -U f1 -d f1

download:  ## fetch the Ergast dump (pinned commit, checksum-verified)
	./scripts/download_ergast.sh

load: up download  ## rebuild the f1 database: Ergast dump + project SQL (sql/NN_*.sql)
	./scripts/load_ergast.sh
