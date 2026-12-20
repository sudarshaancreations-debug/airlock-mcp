.PHONY: install test lint build dev

install:
	./scripts/install.sh

lint:
	.venv/bin/ruff check backend tests

test:
	.venv/bin/pytest -v

build:
	cd frontend && npm run build

dev:
	.venv/bin/airlock dev --demo
