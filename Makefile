.PHONY: setup install dev-setup test test-fast test-cov lint format typecheck check contracts run health clean docker-build docker-run deps-update deps-lock

# Python and UV
PYTHON := .venv/bin/python
PYTEST := .venv/bin/pytest
RUFF := .venv/bin/ruff
MYPY := .venv/bin/mypy
PRE_COMMIT := .venv/bin/pre-commit
UV := python3 -m uv

###################
# Setup
###################

setup:
	$(UV) sync

install:
	$(UV) sync --frozen

dev-setup: setup
	$(PRE_COMMIT) install

###################
# Testing
###################

test:
	$(PYTEST) -v

test-fast:
	$(PYTEST) -q

test-cov:
	$(PYTEST) -v --cov=src --cov-report=term-missing --cov-report=html

contracts:
	$(PYTEST) tests/integration/test_contracts.py -v

test-resilience:
	$(PYTEST) tests/integration/test_resilience.py -v

###################
# Linting & Formatting
###################

lint:
	$(RUFF) check src tests

format:
	$(RUFF) format src tests
	$(RUFF) check --fix src tests

typecheck:
	$(MYPY) src

check: format lint typecheck test

###################
# Running
###################

run:
	$(PYTHON) -m agent.cli summarize-odoo --since-hours 24

health:
	$(PYTHON) -m agent.cli check-health

###################
# Docker
###################

docker-build:
	docker build -f ops/docker/Dockerfile -t ai-agent:latest .

docker-run:
	docker run --env-file .env ai-agent:latest

###################
# Cleanup
###################

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage .mypy_cache .ruff_cache htmlcov

###################
# Dependencies
###################

deps-update:
	$(UV) sync --upgrade

deps-lock:
	$(UV) lock
