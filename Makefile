PYTHON := .venv/bin/python
PIP := .venv/bin/pip
DOCKER ?= docker
IMAGE ?= dinus-bot
CONTAINER ?= dinus-bot
ENV_FILE ?= deploy/docker.env
STATE_VOLUME ?= dinus-state

.PHONY: help install run test lint format format-check content skins-content import-source \
	missing-report check reset-state docker-env docker-build docker-deploy docker-down \
	docker-reset-state docker-logs docker-ps

help:
	@echo "Local development:"
	@echo "  make install         Create .venv and install dependencies"
	@echo "  make run             Run the bot with .env loaded"
	@echo "  make test            Run pytest"
	@echo "  make lint            Run ruff checks"
	@echo "  make format          Format code with ruff"
	@echo "  make format-check    Check formatting with ruff"
	@echo "  make content         Validate dinosaur catalog content"
	@echo "  make skins-content   Validate Valorant skin catalog content"
	@echo "  make import-source   Import the upstream list into the catalog"
	@echo "  make missing-report  Regenerate the missing-image report"
	@echo "  make check           Run tests, lint, format check, and content checks"
	@echo "  make reset-state     Delete local deck and daily claim state for both features"
	@echo ""
	@echo "Raspberry Pi deployment:"
	@echo "  make docker-env      Create $(ENV_FILE) from the example"
	@echo "  make docker-build    Build the $(IMAGE) image"
	@echo "  make docker-deploy   Build the image and replace $(CONTAINER)"
	@echo "  make docker-down     Stop and remove $(CONTAINER)"
	@echo "  make docker-reset-state  Clear Docker state and redeploy $(CONTAINER)"
	@echo "  make docker-logs     Follow $(CONTAINER) logs"
	@echo "  make docker-ps       Show $(CONTAINER) status"

.venv/bin/python:
	python3 -m venv .venv

.venv/.installed: pyproject.toml .venv/bin/python
	$(PIP) install -e ".[dev]"
	touch .venv/.installed

install: .venv/bin/python
	$(PIP) install -e ".[dev]"
	touch .venv/.installed

run: .venv/.installed
	@test -f .env || { echo "Missing .env. Run: cp .env.example .env"; exit 1; }
	set -a; . ./.env; set +a; $(PYTHON) -m dinus_bot

test: .venv/.installed
	.venv/bin/pytest

lint: .venv/.installed
	.venv/bin/ruff check .

format: .venv/.installed
	.venv/bin/ruff format .

format-check: .venv/.installed
	.venv/bin/ruff format --check .

content: .venv/.installed
	$(PYTHON) scripts/check_content.py

skins-content: .venv/.installed
	$(PYTHON) scripts/check_skins.py

import-source: .venv/.installed
	$(PYTHON) scripts/import_source.py

missing-report: .venv/.installed
	$(PYTHON) scripts/update_missing_report.py

check: test lint format-check content skins-content
	git --no-pager diff --check

reset-state:
	@state_dir="$$( \
		if [ -f .env ]; then \
			set -a; . ./.env >/dev/null 2>&1; set +a; \
		fi; \
		if [ -n "$${DINUS_STATE_DIR:-}" ]; then \
			printf '%s' "$${DINUS_STATE_DIR}"; \
		else \
			printf '%s' "$${XDG_STATE_HOME:-$$HOME/.local/state}/dinus-bot"; \
		fi \
	)"; \
	if [ -e "$$state_dir/deck.json" ] || [ -e "$$state_dir/daily.json" ] || \
		[ -e "$$state_dir/skin_deck.json" ] || [ -e "$$state_dir/skin_daily.json" ]; then \
		rm -f "$$state_dir/deck.json" "$$state_dir/daily.json" \
			"$$state_dir/skin_deck.json" "$$state_dir/skin_daily.json"; \
		echo "Cleared local state in $$state_dir."; \
	else \
		echo "No local state found in $$state_dir."; \
	fi

docker-env:
	@if [ ! -f "$(ENV_FILE)" ]; then cp deploy/docker.env.example "$(ENV_FILE)"; chmod 600 "$(ENV_FILE)"; echo "Created $(ENV_FILE). Edit it before deploying."; else chmod 600 "$(ENV_FILE)"; echo "$(ENV_FILE) already exists."; fi

docker-build:
	$(DOCKER) build -t "$(IMAGE)" .

docker-deploy: docker-build
	@test -f "$(ENV_FILE)" || { echo "Missing $(ENV_FILE). Run: make docker-env"; exit 1; }
	-$(DOCKER) rm -f "$(CONTAINER)" >/dev/null 2>&1
	$(DOCKER) run -d --name "$(CONTAINER)" --restart unless-stopped --env-file "$(ENV_FILE)" --mount type=volume,source="$(STATE_VOLUME)",destination=/state "$(IMAGE)"

docker-down:
	-$(DOCKER) rm -f "$(CONTAINER)"

docker-reset-state: docker-build
	@test -f "$(ENV_FILE)" || { echo "Missing $(ENV_FILE). Run: make docker-env"; exit 1; }
	-$(DOCKER) rm -f "$(CONTAINER)" >/dev/null 2>&1
	@if $(DOCKER) volume inspect "$(STATE_VOLUME)" >/dev/null 2>&1; then \
		$(DOCKER) volume rm "$(STATE_VOLUME)" >/dev/null; \
	fi
	$(DOCKER) run -d --name "$(CONTAINER)" --restart unless-stopped --env-file "$(ENV_FILE)" --mount type=volume,source="$(STATE_VOLUME)",destination=/state "$(IMAGE)"
	@echo "Cleared Docker state in volume $(STATE_VOLUME) and redeployed $(CONTAINER)."

docker-logs:
	$(DOCKER) logs -f "$(CONTAINER)"

docker-ps:
	$(DOCKER) ps -a --filter "name=$(CONTAINER)"
